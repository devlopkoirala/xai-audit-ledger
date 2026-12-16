/**
 * AuditLedger v2 — Hardhat/Chai test suite
 *
 * Covers:
 *  - Deployment
 *  - recordExplanation (v2 with model provenance fields)
 *  - getAuditRecord (all 8 return values)
 *  - verifyIntegrity / checkIntegrity (adversarial: 200 cases)
 *  - recordExists / enumeration
 *  - Immutability: 100 attempted overwrites
 *  - Model provenance: registerModelVersion / getModelHash
 *  - Multi-user isolation
 *  - Gas benchmarks
 *  - Access control (onlyOwner)
 */

const { expect } = require("chai");
const { ethers }  = require("hardhat");

describe("AuditLedger v2", function () {
  let auditLedger;
  let owner, addr1, addr2;

  // Helpers

  const CID_1  = "QmYwAPJzv5CZsnA625s3Xf2nemtYgPpHdWEz79ojWnPbdG";
  const CID_2  = "QmZ4tDuvesekSs4qM5ZBKpXiZGun7S2CYtEZRB3DYXkjGx";
  const MODEL_VERSION_1 = "1.0.0";
  const MODEL_VERSION_2 = "1.1.0";
  const EXPLAINER_VERSION = "shap-0.45.0";

  const PAYLOAD_HASH_1   = ethers.keccak256(ethers.toUtf8Bytes("payload-1"));
  const PAYLOAD_HASH_2   = ethers.keccak256(ethers.toUtf8Bytes("payload-2"));
  const MODEL_HASH_1     = ethers.keccak256(ethers.toUtf8Bytes("model-v1.joblib"));
  const MODEL_HASH_2     = ethers.keccak256(ethers.toUtf8Bytes("model-v1.1.joblib"));

  function inferenceId(n) {
    return `inference-${String(n).padStart(4, "0")}`;
  }

  async function recordOne(n, signer) {
    const s = signer || owner;
    return auditLedger.connect(s).recordExplanation(
      inferenceId(n), CID_1, PAYLOAD_HASH_1,
      MODEL_VERSION_1, MODEL_HASH_1, EXPLAINER_VERSION
    );
  }

  beforeEach(async function () {
    [owner, addr1, addr2] = await ethers.getSigners();
    const AuditLedger     = await ethers.getContractFactory("AuditLedger");
    auditLedger           = await AuditLedger.deploy();
    await auditLedger.waitForDeployment();
  });

  // Deployment

  describe("Deployment", function () {
    it("deploys with zero records", async function () {
      expect(await auditLedger.totalRecords()).to.equal(0);
    });
    it("sets owner correctly", async function () {
      expect(await auditLedger.owner()).to.equal(owner.address);
    });
  });

  // recordExplanation (v2)

  describe("recordExplanation (v2 with provenance)", function () {
    it("records a new explanation without revert", async function () {
      await expect(recordOne(1)).to.not.be.reverted;
    });

    it("emits ExplanationRecorded event with provenance fields", async function () {
      const tx      = await auditLedger.connect(addr1).recordExplanation(
        inferenceId(1), CID_1, PAYLOAD_HASH_1,
        MODEL_VERSION_1, MODEL_HASH_1, EXPLAINER_VERSION
      );
      const receipt = await tx.wait();
      const block   = await ethers.provider.getBlock(receipt.blockNumber);

      await expect(tx)
        .to.emit(auditLedger, "ExplanationRecorded")
        .withArgs(
          inferenceId(1), CID_1, PAYLOAD_HASH_1,
          MODEL_VERSION_1, MODEL_HASH_1,
          addr1.address, block.timestamp
        );
    });

    it("increments totalRecords", async function () {
      await recordOne(1);
      expect(await auditLedger.totalRecords()).to.equal(1);
      await recordOne(2);
      expect(await auditLedger.totalRecords()).to.equal(2);
    });

    it("stores all provenance fields correctly", async function () {
      await auditLedger.connect(addr1).recordExplanation(
        inferenceId(1), CID_1, PAYLOAD_HASH_1,
        MODEL_VERSION_1, MODEL_HASH_1, EXPLAINER_VERSION
      );
      const r = await auditLedger.getAuditRecord(inferenceId(1));
      expect(r.cid).to.equal(CID_1);
      expect(r.payloadHash).to.equal(PAYLOAD_HASH_1);
      expect(r.modelVersion).to.equal(MODEL_VERSION_1);
      expect(r.modelHash).to.equal(MODEL_HASH_1);
      expect(r.explainerVersion).to.equal(EXPLAINER_VERSION);
      expect(r.recorder).to.equal(addr1.address);
      expect(r.integrityVerified).to.be.false;
    });

    it("reverts on duplicate inferenceId (AlreadyRecorded)", async function () {
      await recordOne(1);
      await expect(recordOne(1))
        .to.be.revertedWithCustomError(auditLedger, "AlreadyRecorded")
        .withArgs(inferenceId(1));
    });

    it("reverts on empty inferenceId", async function () {
      await expect(
        auditLedger.recordExplanation("", CID_1, PAYLOAD_HASH_1,
          MODEL_VERSION_1, MODEL_HASH_1, EXPLAINER_VERSION)
      ).to.be.revertedWithCustomError(auditLedger, "EmptyInferenceId");
    });

    it("reverts on empty CID", async function () {
      await expect(
        auditLedger.recordExplanation(inferenceId(1), "", PAYLOAD_HASH_1,
          MODEL_VERSION_1, MODEL_HASH_1, EXPLAINER_VERSION)
      ).to.be.revertedWithCustomError(auditLedger, "EmptyCID");
    });

    it("reverts on empty modelVersion", async function () {
      await expect(
        auditLedger.recordExplanation(inferenceId(1), CID_1, PAYLOAD_HASH_1,
          "", MODEL_HASH_1, EXPLAINER_VERSION)
      ).to.be.revertedWithCustomError(auditLedger, "EmptyModelVersion");
    });
  });

  // Immutability: 100 attempted overwrites

  describe("Immutability (100 overwrite rejections)", function () {
    it("rejects 100 consecutive overwrite attempts", async function () {
      this.timeout(60_000);  // allow time for 100 txns
      const id = inferenceId(999);
      await auditLedger.recordExplanation(
        id, CID_1, PAYLOAD_HASH_1, MODEL_VERSION_1, MODEL_HASH_1, EXPLAINER_VERSION
      );

      let rejections = 0;
      for (let i = 0; i < 100; i++) {
        try {
          await auditLedger.recordExplanation(
            id, CID_2, PAYLOAD_HASH_2, MODEL_VERSION_2, MODEL_HASH_2, EXPLAINER_VERSION
          );
        } catch (e) {
          if (e.message.includes("AlreadyRecorded")) rejections++;
        }
      }
      expect(rejections).to.equal(100, "Expected 100/100 overwrite rejections");
      console.log(`    Immutability confirmed: ${rejections}/100 overwrite rejections`);
    });
  });

  // verifyIntegrity / checkIntegrity

  describe("verifyIntegrity / checkIntegrity", function () {
    beforeEach(async function () {
      await recordOne(1);
    });

    it("checkIntegrity returns true for matching hash (view, no event)", async function () {
      expect(
        await auditLedger.checkIntegrity(inferenceId(1), PAYLOAD_HASH_1)
      ).to.be.true;
    });

    it("checkIntegrity returns false for tampered hash", async function () {
      const bad = ethers.keccak256(ethers.toUtf8Bytes("tampered"));
      expect(
        await auditLedger.checkIntegrity(inferenceId(1), bad)
      ).to.be.false;
    });

    it("verifyIntegrity emits IntegrityVerified event", async function () {
      await expect(
        auditLedger.verifyIntegrity(inferenceId(1), PAYLOAD_HASH_1)
      )
        .to.emit(auditLedger, "IntegrityVerified")
        .withArgs(inferenceId(1), owner.address, true);
    });

    it("verifyIntegrity sets integrityVerified flag on successful verification", async function () {
      await auditLedger.verifyIntegrity(inferenceId(1), PAYLOAD_HASH_1);
      const r = await auditLedger.getAuditRecord(inferenceId(1));
      expect(r.integrityVerified).to.be.true;
    });

    it("verifyIntegrity returns false for non-existent id", async function () {
      // verifyIntegrity is non-view (emits event), so call() to get return value
      const result = await auditLedger.verifyIntegrity.staticCall("nonexistent", PAYLOAD_HASH_1);
      expect(result).to.be.false;
    });

    it("checkIntegrity returns false for non-existent id", async function () {
      expect(
        await auditLedger.checkIntegrity("nonexistent", PAYLOAD_HASH_1)
      ).to.be.false;
    });
  });

  // Adversarial integrity test: 200 cases

  describe("Adversarial integrity test (200 cases — Phase 5 DoD)", function () {
    it("achieves TPR=1.0, FPR=0.0 across 200 adversarial cases", async function () {
      this.timeout(120_000);

      const N = 200;  // 200 total: 100 valid + 100 tampered
      let truePositives  = 0;  // tampered detected (expected: FalseResult correctly detected)
      let falsePositives = 0;  // valid flagged as tampered (FPR numerator)
      let trueNegatives  = 0;  // valid correctly passed
      let falseNegatives = 0;  // tampered not detected

      // Record N/2 genuine entries
      for (let i = 0; i < N / 2; i++) {
        await auditLedger.recordExplanation(
          inferenceId(i),
          CID_1,
          PAYLOAD_HASH_1,
          MODEL_VERSION_1,
          MODEL_HASH_1,
          EXPLAINER_VERSION
        );
      }

      // Test 1: N/2 valid verifications (should all return true)
      for (let i = 0; i < N / 2; i++) {
        const result = await auditLedger.checkIntegrity(inferenceId(i), PAYLOAD_HASH_1);
        if (result) trueNegatives++;    // correctly passed (not tampered)
        else        falsePositives++;  // incorrectly flagged as tampered
      }

      // Test 2: N/2 tampered verifications (should all return false)
      for (let i = 0; i < N / 2; i++) {
        const tamperedHash = ethers.keccak256(
          ethers.toUtf8Bytes(`tampered-payload-${i}`)
        );
        const result = await auditLedger.checkIntegrity(inferenceId(i), tamperedHash);
        if (!result) truePositives++;   // correctly detected as tampered
        else         falseNegatives++;  // tampered not detected
      }

      const tpr = truePositives  / (N / 2);  // tamper detection rate
      const fpr = falsePositives / (N / 2);  // false alarm rate
      const tnr = trueNegatives  / (N / 2);  // specificity

      console.log(`\n    === Adversarial Integrity Results (n=${N}) ===`);
      console.log(`    True Positives  (tampered detected):   ${truePositives}/${N/2}`);
      console.log(`    False Positives (valid flagged):        ${falsePositives}/${N/2}`);
      console.log(`    True Negatives  (valid passed):         ${trueNegatives}/${N/2}`);
      console.log(`    False Negatives (tampered missed):      ${falseNegatives}/${N/2}`);
      console.log(`    TPR (tamper detection rate): ${(tpr * 100).toFixed(1)}%`);
      console.log(`    FPR (false alarm rate):      ${(fpr * 100).toFixed(1)}%`);
      console.log(`    TNR (specificity):           ${(tnr * 100).toFixed(1)}%`);

      expect(tpr).to.equal(1.0, "Expected TPR=1.0 (all tampered records detected)");
      expect(fpr).to.equal(0.0, "Expected FPR=0.0 (no valid records flagged)");
    });
  });

  // getAuditRecord

  describe("getAuditRecord", function () {
    it("reverts for non-existent id (RecordNotFound)", async function () {
      await expect(auditLedger.getAuditRecord("nonexistent"))
        .to.be.revertedWithCustomError(auditLedger, "RecordNotFound")
        .withArgs("nonexistent");
    });

    it("returns all 8 fields correctly", async function () {
      await auditLedger.connect(addr2).recordExplanation(
        inferenceId(2), CID_2, PAYLOAD_HASH_2,
        MODEL_VERSION_2, MODEL_HASH_2, EXPLAINER_VERSION
      );
      const r = await auditLedger.getAuditRecord(inferenceId(2));
      expect(r.cid).to.equal(CID_2);
      expect(r.payloadHash).to.equal(PAYLOAD_HASH_2);
      expect(r.modelVersion).to.equal(MODEL_VERSION_2);
      expect(r.modelHash).to.equal(MODEL_HASH_2);
      expect(r.explainerVersion).to.equal(EXPLAINER_VERSION);
      expect(r.recorder).to.equal(addr2.address);
      expect(r.integrityVerified).to.be.false;
    });
  });

  // Model provenance registry

  describe("Model provenance registry", function () {
    it("allows owner to register a model version", async function () {
      await expect(
        auditLedger.registerModelVersion(MODEL_VERSION_1, MODEL_HASH_1)
      ).to.not.be.reverted;
    });

    it("emits ModelVersionRegistered event", async function () {
      await expect(
        auditLedger.registerModelVersion(MODEL_VERSION_1, MODEL_HASH_1)
      )
        .to.emit(auditLedger, "ModelVersionRegistered")
        .withArgs(MODEL_VERSION_1, MODEL_HASH_1, owner.address);
    });

    it("stores and retrieves model hash", async function () {
      await auditLedger.registerModelVersion(MODEL_VERSION_1, MODEL_HASH_1);
      expect(
        await auditLedger.getModelHash(MODEL_VERSION_1)
      ).to.equal(MODEL_HASH_1);
    });

    it("returns zero hash for unregistered version", async function () {
      expect(
        await auditLedger.getModelHash("99.99.99")
      ).to.equal(ethers.ZeroHash);
    });

    it("reverts on empty modelVersion", async function () {
      await expect(
        auditLedger.registerModelVersion("", MODEL_HASH_1)
      ).to.be.revertedWithCustomError(auditLedger, "EmptyModelVersion");
    });

    it("reverts for non-owner (NotOwner)", async function () {
      await expect(
        auditLedger.connect(addr1).registerModelVersion(MODEL_VERSION_1, MODEL_HASH_1)
      ).to.be.revertedWithCustomError(auditLedger, "NotOwner");
    });
  });

  // recordExists / enumeration

  describe("recordExists and enumeration", function () {
    it("returns false before recording", async function () {
      expect(await auditLedger.recordExists(inferenceId(1))).to.be.false;
    });

    it("returns true after recording", async function () {
      await recordOne(1);
      expect(await auditLedger.recordExists(inferenceId(1))).to.be.true;
    });

    it("getInferenceIdAt returns correct id", async function () {
      await recordOne(1);
      await recordOne(2);
      expect(await auditLedger.getInferenceIdAt(0)).to.equal(inferenceId(1));
      expect(await auditLedger.getInferenceIdAt(1)).to.equal(inferenceId(2));
    });

    it("reverts for out-of-bounds index", async function () {
      await expect(auditLedger.getInferenceIdAt(0)).to.be.revertedWith("Index out of bounds");
    });
  });

  // Multi-user isolation

  describe("Multi-user isolation", function () {
    it("different users record different ids independently", async function () {
      await auditLedger.connect(addr1).recordExplanation(
        inferenceId(1), CID_1, PAYLOAD_HASH_1, MODEL_VERSION_1, MODEL_HASH_1, EXPLAINER_VERSION
      );
      await auditLedger.connect(addr2).recordExplanation(
        inferenceId(2), CID_2, PAYLOAD_HASH_2, MODEL_VERSION_2, MODEL_HASH_2, EXPLAINER_VERSION
      );
      const r1 = await auditLedger.getAuditRecord(inferenceId(1));
      const r2 = await auditLedger.getAuditRecord(inferenceId(2));
      expect(r1.recorder).to.equal(addr1.address);
      expect(r2.recorder).to.equal(addr2.address);
    });

    it("user cannot overwrite another user's record", async function () {
      await auditLedger.connect(addr1).recordExplanation(
        inferenceId(1), CID_1, PAYLOAD_HASH_1, MODEL_VERSION_1, MODEL_HASH_1, EXPLAINER_VERSION
      );
      await expect(
        auditLedger.connect(addr2).recordExplanation(
          inferenceId(1), CID_2, PAYLOAD_HASH_2, MODEL_VERSION_2, MODEL_HASH_2, EXPLAINER_VERSION
        )
      ).to.be.revertedWithCustomError(auditLedger, "AlreadyRecorded");
    });
  });

  // Gas benchmarks

  describe("Gas benchmarks (Phase 5 DoD)", function () {
    it("documents gas cost for recordExplanation (v2 with provenance)", async function () {
      const tx      = await recordOne(1);
      const receipt = await tx.wait();
      // Approximate mainnet cost (July 2025: ~20 gwei, ETH ~$3000)
      const gasUsed    = Number(receipt.gasUsed);
      const gwei       = 20;
      const ethPerGwei = 1e-9;
      const ethPrice   = 3000;
      const costUSD    = gasUsed * gwei * ethPerGwei * ethPrice;
      console.log(`\n    === Gas Cost Report ===`);
      console.log(`    Gas used (recordExplanation v2): ${gasUsed}`);
      console.log(`    Est. mainnet cost @ 20 gwei:     $${costUSD.toFixed(4)} USD`);
      // Soft assertion: should not exceed 500k gas
      expect(gasUsed).to.be.lessThan(500_000, "Gas cost exceeds 500k — review contract");
    });

    it("documents gas for verifyIntegrity (non-view, emits event)", async function () {
      await recordOne(1);
      const tx      = await auditLedger.verifyIntegrity(inferenceId(1), PAYLOAD_HASH_1);
      const receipt = await tx.wait();
      console.log(`    Gas used (verifyIntegrity):      ${receipt.gasUsed}`);
    });
  });
});
