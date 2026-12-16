// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/**
 * @title AuditLedger
 * @notice Immutable on-chain registry for XAI audit records.
 *
 * Each record binds:
 *   - The IPFS CID of the full explanation payload (off-chain storage)
 *   - SHA-256 hash of the payload (content integrity)
 *   - Model version string and model file hash (provenance tracking)
 *   - Explainer version string (reproducibility of explanations)
 *   - Block timestamp and submitter address (non-repudiation)
 *
 * Records are write-once: once an inferenceId is recorded it cannot be
 * overwritten, ensuring immutability of the audit trail.
 *
 * Regulatory replay: given an inferenceId, any auditor can reconstruct
 * the full explanation from IPFS using the stored CID and independently
 * verify integrity via verifyIntegrity().
 */
contract AuditLedger {
    // Data Structures

    struct AuditRecord {
        string  cid;              // IPFS CID of full explanation payload
        bytes32 payloadHash;      // SHA-256 of payload (integrity check)
        string  modelVersion;     // Semantic version of model (e.g. "1.0.0")
        bytes32 modelHash;        // SHA-256 of serialised model file
        string  explainerVersion; // XAI method + version (e.g. "shap-0.45.0")
        uint256 timestamp;        // block.timestamp at recording
        address recorder;         // msg.sender
        bool    integrityVerified; // true once verifyIntegrity() confirms OK
    }

    /// @dev inferenceId → AuditRecord
    mapping(string => AuditRecord) private _records;

    /// @dev Track which inferenceIds have been recorded
    mapping(string => bool) private _exists;

    /// @dev Ordered list of all inference IDs (for enumeration / replay)
    string[] private _inferenceIds;

    // Model Provenance Registry

    /// @dev modelVersion → modelHash (registered by authorised deployer)
    mapping(string => bytes32) private _modelRegistry;

    /// @dev Contract owner for model registry management
    address public immutable owner;

    // Events

    /// @notice Emitted when a new explanation is recorded on-chain.
    event ExplanationRecorded(
        string indexed inferenceId,
        string          cid,
        bytes32         payloadHash,
        string          modelVersion,
        bytes32         modelHash,
        address indexed recorder,
        uint256         timestamp
    );

    /// @notice Emitted when integrity is successfully verified.
    event IntegrityVerified(
        string indexed inferenceId,
        address indexed verifier,
        bool            result
    );

    /// @notice Emitted when a model version is registered in the provenance log.
    event ModelVersionRegistered(
        string          modelVersion,
        bytes32         modelHash,
        address indexed registrar
    );

    // Errors

    error AlreadyRecorded(string inferenceId);
    error RecordNotFound(string inferenceId);
    error EmptyInferenceId();
    error EmptyCID();
    error EmptyModelVersion();
    error NotOwner();

    // Constructor

    constructor() {
        owner = msg.sender;
    }

    // Modifiers

    modifier onlyOwner() {
        if (msg.sender != owner) revert NotOwner();
        _;
    }

    // Model Provenance Functions

    /**
     * @notice Register a model version and its file hash in the provenance log.
     * @param modelVersion Semantic version string (e.g. "1.0.0").
     * @param modelHash    SHA-256 hash of the serialised model file.
     *
     * Auditors can verify the exact model used for any inference by comparing
     * the on-chain modelHash with the hash of the model file they hold.
     */
    function registerModelVersion(
        string calldata modelVersion,
        bytes32 modelHash
    ) external onlyOwner {
        if (bytes(modelVersion).length == 0) revert EmptyModelVersion();
        _modelRegistry[modelVersion] = modelHash;
        emit ModelVersionRegistered(modelVersion, modelHash, msg.sender);
    }

    /**
     * @notice Look up the registered hash for a model version.
     */
    function getModelHash(string calldata modelVersion)
        external
        view
        returns (bytes32)
    {
        return _modelRegistry[modelVersion];
    }

    // Core Audit Functions

    /**
     * @notice Record an XAI audit explanation on-chain.
     *
     * Cryptographically binds inference identity, IPFS content address,
     * payload integrity hash, and model provenance in a single immutable record.
     *
     * @param inferenceId     Unique identifier for this inference run (UUID).
     * @param cid             IPFS CID of the stored audit payload.
     * @param payloadHash     SHA-256 hash of the audit payload (bytes32).
     * @param modelVersion    Semantic version of the model used.
     * @param modelHash       SHA-256 hash of the model file.
     * @param explainerVersion XAI library and version string.
     */
    function recordExplanation(
        string  calldata inferenceId,
        string  calldata cid,
        bytes32          payloadHash,
        string  calldata modelVersion,
        bytes32          modelHash,
        string  calldata explainerVersion
    ) external {
        if (bytes(inferenceId).length == 0)   revert EmptyInferenceId();
        if (bytes(cid).length == 0)            revert EmptyCID();
        if (bytes(modelVersion).length == 0)   revert EmptyModelVersion();
        if (_exists[inferenceId])              revert AlreadyRecorded(inferenceId);

        _records[inferenceId] = AuditRecord({
            cid:               cid,
            payloadHash:       payloadHash,
            modelVersion:      modelVersion,
            modelHash:         modelHash,
            explainerVersion:  explainerVersion,
            timestamp:         block.timestamp,
            recorder:          msg.sender,
            integrityVerified: false
        });
        _exists[inferenceId] = true;
        _inferenceIds.push(inferenceId);

        emit ExplanationRecorded(
            inferenceId,
            cid,
            payloadHash,
            modelVersion,
            modelHash,
            msg.sender,
            block.timestamp
        );
    }

    /**
     * @notice Retrieve a stored audit record.
     * @return cid              IPFS CID.
     * @return payloadHash      SHA-256 hash of the payload.
     * @return modelVersion     Model version string.
     * @return modelHash        Model file hash.
     * @return explainerVersion XAI version string.
     * @return timestamp        Block timestamp when recorded.
     * @return recorder         Address that submitted the record.
     * @return integrityVerified Whether integrity has been confirmed on-chain.
     */
    function getAuditRecord(string calldata inferenceId)
        external
        view
        returns (
            string  memory cid,
            bytes32        payloadHash,
            string  memory modelVersion,
            bytes32        modelHash,
            string  memory explainerVersion,
            uint256        timestamp,
            address        recorder,
            bool           integrityVerified
        )
    {
        if (!_exists[inferenceId]) revert RecordNotFound(inferenceId);
        AuditRecord storage r = _records[inferenceId];
        return (
            r.cid,
            r.payloadHash,
            r.modelVersion,
            r.modelHash,
            r.explainerVersion,
            r.timestamp,
            r.recorder,
            r.integrityVerified
        );
    }

    /**
     * @notice Verify that a recomputed hash matches the stored payload hash.
     *
     * @param inferenceId  The inference run identifier.
     * @param computedHash SHA-256 hash recomputed from the raw payload.
     * @return True if hashes match (payload untampered), false otherwise.
     */
    function verifyIntegrity(
        string  calldata inferenceId,
        bytes32          computedHash
    ) external returns (bool) {
        if (!_exists[inferenceId]) {
            emit IntegrityVerified(inferenceId, msg.sender, false);
            return false;
        }
        bool result = _records[inferenceId].payloadHash == computedHash;
        // Persist verified state for efficient future queries
        if (result && !_records[inferenceId].integrityVerified) {
            _records[inferenceId].integrityVerified = true;
        }
        emit IntegrityVerified(inferenceId, msg.sender, result);
        return result;
    }

    /**
     * @notice Read-only integrity check (no state change, no event).
     * Suitable for view-only callers that do not want to emit events.
     */
    function checkIntegrity(
        string  calldata inferenceId,
        bytes32          computedHash
    ) external view returns (bool) {
        if (!_exists[inferenceId]) return false;
        return _records[inferenceId].payloadHash == computedHash;
    }

    // Utility Functions

    /**
     * @notice Check whether an inferenceId has been recorded.
     */
    function recordExists(string calldata inferenceId)
        external
        view
        returns (bool)
    {
        return _exists[inferenceId];
    }

    /**
     * @notice Return the total number of recorded explanations.
     */
    function totalRecords() external view returns (uint256) {
        return _inferenceIds.length;
    }

    /**
     * @notice Return the inferenceId at a given index (for enumeration / replay).
     */
    function getInferenceIdAt(uint256 index)
        external
        view
        returns (string memory)
    {
        require(index < _inferenceIds.length, "Index out of bounds");
        return _inferenceIds[index];
    }
}
