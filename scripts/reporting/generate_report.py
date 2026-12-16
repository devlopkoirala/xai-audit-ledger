"""
generate_report.py
==================
Generates BCSE497J_Project_Report_Bistrit_Koirala.docx
Follows the exact template from the Project-I Report format.

Run:
    python scripts/generate_report.py
"""

from docx import Document
from docx.shared import Pt, Inches, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import os

doc = Document()

# ── Page margins (1 inch all sides) ──────────────────────────────────────────
for section in doc.sections:
    section.top_margin    = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin   = Inches(1.25)
    section.right_margin  = Inches(1.25)

# ── Style helpers ─────────────────────────────────────────────────────────────
def set_font(run, name="Times New Roman", size=12, bold=False,
             italic=False, color=None):
    run.font.name  = name
    run.font.size  = Pt(size)
    run.font.bold  = bold
    run.font.italic = italic
    if color:
        run.font.color.rgb = RGBColor(*color)

def heading(text, level=1, size=14, bold=True, upper=False,
            align=WD_ALIGN_PARAGRAPH.CENTER, space_before=12, space_after=6):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after  = Pt(space_after)
    p.paragraph_format.line_spacing = Pt(18)
    run = p.add_run(text.upper() if upper else text)
    set_font(run, size=size, bold=bold)
    return p

def sub_heading(text, size=13, bold=True, space_before=8):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after  = Pt(4)
    p.paragraph_format.line_spacing = Pt(18)
    run = p.add_run(text)
    set_font(run, size=size, bold=bold)
    return p

def sub_sub_heading(text, size=12, bold=True, italic=True):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after  = Pt(3)
    run = p.add_run(text)
    set_font(run, size=size, bold=bold, italic=italic)
    return p

def body(text, size=12, line_spacing=1.15, space_before=0, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after  = Pt(4)
    p.paragraph_format.line_spacing = Pt(size * line_spacing + 2)
    run = p.add_run(text)
    set_font(run, size=size)
    return p

def bullet(text, size=12):
    p = doc.add_paragraph(style="List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.line_spacing = Pt(14)
    p.paragraph_format.space_after  = Pt(2)
    run = p.add_run(text)
    set_font(run, size=size)
    return p

def page_break():
    doc.add_page_break()

# ─────────────────────────────────────────────────────────────────────────────
# TITLE PAGE
# ─────────────────────────────────────────────────────────────────────────────
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(4)
run = p.add_run("BCSE497J - Project-I")
set_font(run, size=14, bold=True)

doc.add_paragraph()
doc.add_paragraph()

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(24)
p.paragraph_format.line_spacing = Pt(24)
run = p.add_run(
    "XAI AUDIT LEDGER: SDN ENFORCED IMMUTABLE EXPLAINABILITY\n"
    "PIPELINE FOR FINANCIAL AI"
)
set_font(run, size=16, bold=True)

doc.add_paragraph()
doc.add_paragraph()

# Student details table
tbl = doc.add_table(rows=1, cols=2)
tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
tbl.style = "Table Grid"
for border_elem in ["top", "left", "bottom", "right", "insideH", "insideV"]:
    for cell in tbl.rows[0].cells:
        tc = cell._tc
        tcPr = tc.get_or_add_tcPr()

row0 = tbl.rows[0]
row0.cells[0].text = "23BCE2298"
row0.cells[1].text = "KOIRALA. BISTRIT"
for cell in row0.cells:
    for p in cell.paragraphs:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for run in p.runs:
            set_font(run, size=13, bold=True)

# Remove table borders (per template)
tbl.style = "Table Grid"

doc.add_paragraph()

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = p.add_run("Under the Supervision of")
set_font(run, size=13)

doc.add_paragraph()

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.line_spacing = Pt(20)
run = p.add_run("Prof. Priyanka N\nAssistant Professor\nSchool of Computer Science and Engineering (SCOPE)")
set_font(run, size=13, bold=True)

doc.add_paragraph()
doc.add_paragraph()

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.line_spacing = Pt(20)
run = p.add_run(
    "B.Tech.\nin\nComputer Science and Engineering\n\n"
    "School of Computer Science and Engineering\n\n\n"
    "September 2026"
)
set_font(run, size=13)

page_break()

# ─────────────────────────────────────────────────────────────────────────────
# ABSTRACT
# ─────────────────────────────────────────────────────────────────────────────
heading("ABSTRACT", size=14, upper=True, space_before=0)

body(
    "The rapid proliferation of AI-driven automated decision-making in high-stakes "
    "financial domains — fraud detection and credit scoring — has created an urgent "
    "regulatory and technical challenge: how can institutions provide cryptographically "
    "verifiable, tamper-evident explanations for each AI decision, as mandated by GDPR "
    "Article 22 and EU AI Act Article 13? Existing approaches treat explainability, "
    "blockchain audit logging, and network security as independent concerns, leaving a "
    "critical gap: no prior system propagates an application-layer cryptographic "
    "integrity failure to the network enforcement layer in real time.",
    line_spacing=1.15
)
body(
    "This project presents the XAI Audit Ledger — a cross-layer audit pipeline that "
    "cryptographically binds per-inference SHAP (SHapley Additive exPlanations) outputs "
    "from financial AI models to immutable Ethereum blockchain records, and dynamically "
    "enforces network-level host isolation via Software-Defined Networking (SDN) when "
    "explanation tampering or high-risk fraud predictions are detected. Each inference "
    "generates a 17-field JSON audit payload whose SHA-256 self-referential hash is "
    "anchored on a write-once Ethereum smart contract (AuditLedger.sol) via IPFS "
    "content-addressed storage. When integrity verification detects a tampered "
    "explanation, the system automatically installs a priority-200 OpenFlow DROP rule "
    "on all connected switches, physically isolating the offending host within "
    "milliseconds.",
    line_spacing=1.15
)
body(
    "The system is validated on 590,526 IEEE-CIS fraud transactions (AUC-ROC = 0.9524, "
    "F1 = 0.689 at cost-based threshold) and 1,000 UCI South German Credit instances "
    "(AUC = 0.8236). Tamper detection achieves TPR = 1.0 and FPR = 0.0 across 200 "
    "adversarial test cases. End-to-end audit latency is P95 = 869 ms, well within the "
    "2,000 ms operational threshold. SDN enforcement installs block rules in under 4 ms. "
    "The smart contract costs approximately $0.014 per audit record at current mainnet "
    "gas prices. The system achieves Technology Readiness Level 6 (TRL-6), demonstrated "
    "in a relevant deployment environment using Docker Compose, Mininet, and Ryu "
    "OpenFlow 1.3.",
    line_spacing=1.15
)

p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(8)
run = p.add_run(
    "Keywords — Explainable AI, SHAP, Blockchain, Smart Contract, IPFS, "
    "Software-Defined Networking, OpenFlow, Fraud Detection, GDPR Compliance, "
    "Tamper Detection, Audit Trail."
)
set_font(run, size=12, bold=False, italic=True)
p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

page_break()

# ─────────────────────────────────────────────────────────────────────────────
# TABLE OF CONTENTS
# ─────────────────────────────────────────────────────────────────────────────
heading("TABLE OF CONTENTS", size=14, upper=True)

toc_data = [
    ("Sl.No", "Contents", "Page No."),
    ("", "Abstract", "i"),
    ("1.", "INTRODUCTION", "1"),
    ("", "1.1 Background", "1"),
    ("", "1.2 Motivation", "1"),
    ("", "1.3 Scope of the Project", "2"),
    ("2.", "PROJECT DESCRIPTION AND GOALS", "3"),
    ("", "2.1 Literature Review", "3"),
    ("", "2.2 Research Gap", "5"),
    ("", "2.3 Objectives", "6"),
    ("", "2.4 Problem Statement", "6"),
    ("", "2.5 Project Plan", "7"),
    ("3.", "TECHNICAL SPECIFICATION", "8"),
    ("", "3.1 Requirements", "8"),
    ("", "     3.1.1 Functional", "8"),
    ("", "     3.1.2 Non-Functional", "9"),
    ("", "3.2 Feasibility Study", "9"),
    ("", "     3.2.1 Technical Feasibility", "9"),
    ("", "     3.2.2 Economic Feasibility", "10"),
    ("", "     3.2.3 Social Feasibility", "10"),
    ("", "3.3 System Specification", "11"),
    ("", "     3.3.1 Hardware Specification", "11"),
    ("", "     3.3.2 Software Specification", "11"),
    ("4.", "DESIGN APPROACH AND DETAILS", "12"),
    ("", "4.1 System Architecture", "12"),
    ("", "4.2 Design", "13"),
    ("", "     4.2.1 Data Flow Diagram", "13"),
    ("", "     4.2.2 Use Case Diagram", "14"),
    ("", "     4.2.3 Class Diagram", "15"),
    ("", "     4.2.4 Sequence Diagram", "16"),
    ("5.", "REFERENCES", "17"),
]

toc_tbl = doc.add_table(rows=len(toc_data), cols=3)
toc_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
toc_tbl.style = "Table Grid"

col_widths = [Inches(0.6), Inches(4.2), Inches(0.9)]
for i, (sn, content, pg) in enumerate(toc_data):
    row = toc_tbl.rows[i]
    row.cells[0].width = col_widths[0]
    row.cells[1].width = col_widths[1]
    row.cells[2].width = col_widths[2]
    is_header = (i == 0)
    for ci, txt in enumerate([sn, content, pg]):
        cell = row.cells[ci]
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if ci != 1 else WD_ALIGN_PARAGRAPH.LEFT
        run = p.add_run(txt)
        set_font(run, size=12, bold=is_header or (content.isupper() and ci == 1 and not is_header))

page_break()

# ─────────────────────────────────────────────────────────────────────────────
# CHAPTER 1 — INTRODUCTION
# ─────────────────────────────────────────────────────────────────────────────
heading("1. INTRODUCTION", size=14, upper=True, align=WD_ALIGN_PARAGRAPH.LEFT, space_before=0)

sub_heading("1.1 Background")
body(
    "The integration of machine learning and artificial intelligence into high-stakes "
    "financial decision-making has accelerated dramatically over the past decade. Banks, "
    "payment processors, and credit institutions now deploy AI-driven models to detect "
    "fraudulent transactions, evaluate creditworthiness, and flag suspicious activity in "
    "real time. These systems process millions of transactions daily, often making "
    "consequential decisions — approving or blocking transactions, granting or denying "
    "credit — in fractions of a second, with no direct human involvement.",
    line_spacing=1.15
)
body(
    "This automation introduces a fundamental accountability problem. When an AI system "
    "denies a loan, blocks a transaction, or flags an account as fraudulent, the affected "
    "individual has a legal right to understand why. The General Data Protection Regulation "
    "(GDPR) Article 22 establishes the right to obtain meaningful information about the "
    "logic of automated decisions. The EU AI Act Article 13 further mandates traceability "
    "and auditability for high-risk AI systems deployed in financial services.",
    line_spacing=1.15
)
body(
    "However, existing explainability tools such as SHAP and LIME generate explanations "
    "as ephemeral in-memory objects that are discarded after each inference. Nothing "
    "prevents a compliance officer from generating a post-hoc explanation that differs "
    "from what the model actually computed at decision time. This creates a fundamental "
    "gap between the legal obligation for explainability and the technical capacity to "
    "verify that the explanation provided is authentic.",
    line_spacing=1.15
)

sub_heading("1.2 Motivation")
body(
    "The motivation for this project arises from three converging challenges in financial "
    "AI governance. First, regulators worldwide are demanding technically verifiable audit "
    "trails — not just procedural compliance documentation — for AI decisions that affect "
    "individuals' financial lives. Second, adversarial research has demonstrated that "
    "SHAP and LIME explanations can be manipulated by insiders or compromised systems to "
    "produce misleading outputs that satisfy compliance checks while hiding discriminatory "
    "or erroneous model behaviour. Third, no existing system integrates explainability "
    "recording, cryptographic integrity verification, and automated network enforcement "
    "into a single, unified pipeline.",
    line_spacing=1.15
)
body(
    "The financial sector's unique threat landscape compounds these challenges. A rogue "
    "credit officer can retroactively alter a SHAP explanation to cover up a biased "
    "decision. An external attacker can attempt to inject fabricated audit records. A "
    "compromised ML backend can generate SHAP values that do not correspond to what the "
    "model actually computed. Each of these attack vectors is invisible to traditional "
    "compliance frameworks. This project is motivated by the need to close all three "
    "integration gaps simultaneously — combining explainability, blockchain immutability, "
    "and network enforcement in one verifiable system.",
    line_spacing=1.15
)

sub_heading("1.3 Scope of the Project")
body(
    "The scope of this project covers the design, implementation, and experimental "
    "validation of the XAI Audit Ledger — a cross-layer audit pipeline for financial AI "
    "systems. The project targets two specific financial AI use cases: transaction fraud "
    "detection using the IEEE-CIS Fraud Detection dataset (590,526 real bank transactions) "
    "and credit risk scoring using the UCI South German Credit dataset (1,000 instances). "
    "These datasets represent the primary regulatory domains covered by GDPR Article 22 "
    "and EU AI Act Article 13.",
    line_spacing=1.15
)
body(
    "The scope includes: (1) training and evaluating XGBoost ensemble models on both "
    "datasets; (2) integrating SHAP TreeExplainer and LIME for per-inference explanation "
    "generation; (3) implementing a 17-field JSON audit payload schema with SHA-256 "
    "self-referential cryptographic binding; (4) deploying an Ethereum smart contract "
    "(AuditLedger.sol) for write-once immutable record storage; (5) integrating IPFS "
    "content-addressed storage for off-chain payload archival; (6) deploying a Ryu SDN "
    "controller with OpenFlow 1.3 for dynamic network enforcement triggered by audit "
    "integrity state; and (7) benchmarking end-to-end latency, tamper detection accuracy, "
    "and gas cost across 500 inference cycles. The system does not cover real-time "
    "streaming inference at scale, multi-party federated learning, or deployment on "
    "public Ethereum mainnet, which are identified as future work.",
    line_spacing=1.15
)

page_break()

# ─────────────────────────────────────────────────────────────────────────────
# CHAPTER 2 — PROJECT DESCRIPTION AND GOALS
# ─────────────────────────────────────────────────────────────────────────────
heading("2. PROJECT DESCRIPTION AND GOALS", size=14, upper=True,
        align=WD_ALIGN_PARAGRAPH.LEFT, space_before=0)

sub_heading("2.1 Literature Review")
body(
    "A systematic review of over 40 papers published between 2016 and 2025 was conducted "
    "across four clusters: XAI methods for financial AI, blockchain-based audit logging, "
    "SDN-based access control, and financial AI compliance frameworks. Key findings from "
    "each cluster are summarised below.",
    line_spacing=1.15
)

sub_sub_heading("XAI Methods for Financial AI")
body(
    "Lundberg and Lee (2017) introduced SHAP (SHapley Additive exPlanations), a unified "
    "framework for local feature attribution based on cooperative game theory. SHAP "
    "TreeExplainer enables exact polynomial-time computation for tree ensembles, making "
    "it the de facto standard for XGBoost and Random Forest explanations. Ribeiro et al. "
    "(2016) introduced LIME (Local Interpretable Model-agnostic Explanations), a "
    "perturbation-based approach for any black-box classifier. Both methods have been "
    "widely applied to credit scoring, loan approval, and fraud detection. However, a "
    "consistent finding across all surveyed papers is that neither SHAP nor LIME provides "
    "any mechanism for persistence, tamper-evidence, or post-hoc verifiability of "
    "generated explanations. Slack et al. (2020) demonstrated that adversarial scaffolding "
    "can manipulate SHAP and LIME outputs to produce compliant-looking explanations for "
    "biased models, directly motivating the need for cryptographic binding.",
    line_spacing=1.15
)

sub_sub_heading("Blockchain-Based Audit Logging")
body(
    "Nakamoto (2008) established the foundational immutability principle of blockchain "
    "systems. Subsequent works have applied blockchain audit logging to healthcare data "
    "(MedRec, Azaria et al. 2016), supply chain provenance (ProvChain, Liang et al. 2017), "
    "and IoT data integrity (Xu et al. 2022). In the AI domain, IBM Corporation's "
    "US Patent US20240267239A1 (2024) stores model version hashes and training metadata "
    "on-chain for model governance. However, none of these systems store or verify "
    "per-inference local explanations. They verify which model was deployed, not why a "
    "specific decision was made. Malhotra et al. (2023) proposed a blockchain-based "
    "proof-of-authenticity framework for XAI, but did not provide per-inference binding "
    "or SDN enforcement.",
    line_spacing=1.15
)

sub_sub_heading("SDN-Based Access Control")
body(
    "McKeown et al. (2008) introduced OpenFlow, enabling programmatic control of network "
    "forwarding rules from a centralised controller. Ryu is a widely deployed Python-based "
    "SDN controller supporting OpenFlow 1.3. Prior works use SDN for intrusion detection "
    "(Zavrak and Iskefiyeli 2023), dynamic ACL enforcement, and network function "
    "virtualisation. A consistent limitation identified in all surveyed SDN security "
    "papers is that enforcement is triggered by network-layer signals — traffic patterns, "
    "IP reputation, or administrator rules — with no visibility into application-layer "
    "cryptographic or AI audit state. The cross-layer integration gap is the specific "
    "contribution of this project.",
    line_spacing=1.15
)

sub_sub_heading("Financial AI Compliance Frameworks")
body(
    "GDPR Article 22 establishes the right to meaningful information about the logic "
    "of automated decisions affecting individuals. EU AI Act Article 13 mandates "
    "transparency and traceability for high-risk AI systems in financial services. "
    "Selbst and Powles (2017) analysed the legal basis and scope of explanation duties "
    "under GDPR, confirming the obligation is substantive but leaving the technical "
    "compliance mechanism undefined. A 2023 arXiv analysis ('Bridging the Transparency "
    "Gap') mapped EU AI Act requirements onto existing XAI capabilities, finding that "
    "current tools satisfy the transparency requirement but not the auditability and "
    "verifiability requirement — the same gap this project addresses.",
    line_spacing=1.15
)

sub_heading("2.2 Research Gap")
body(
    "The systematic literature review identified the following primary research gap, "
    "which has not been addressed by any prior work reviewed:",
    line_spacing=1.15
)
bullet(
    "XAI methods (SHAP/LIME) produce ephemeral, unverifiable outputs. An insider with "
    "system access can retroactively fabricate a compliant-looking explanation once the "
    "values leave process memory. No existing XAI framework provides cryptographic binding "
    "between the computed explanation and the input that produced it."
)
bullet(
    "Blockchain audit systems anchor model-level metadata but do not capture or bind "
    "per-inference explanation values. They verify which model was used, not why a "
    "specific decision was made for a specific individual at a specific time."
)
bullet(
    "SDN enforcement systems react exclusively to network-layer signals. They have no "
    "visibility into application-layer cryptographic integrity state and cannot respond "
    "to AI audit failures."
)
bullet(
    "No prior work has implemented or measured a cross-layer feedback loop from AI "
    "explanation integrity verification, through blockchain tamper detection, to SDN "
    "OpenFlow policy enforcement — all within a single reproducible system."
)
body(
    "The core gap is the absence of a unified pipeline that closes all three integration "
    "boundaries simultaneously. This project fills that gap.",
    line_spacing=1.15
)

sub_heading("2.3 Objectives")
objectives = [
    "To design and implement a cross-layer audit pipeline that cryptographically binds "
    "per-inference SHAP explanations from financial fraud and credit risk models to "
    "immutable Ethereum blockchain records via IPFS content-addressed storage.",

    "To achieve TPR = 1.0 and FPR = 0.0 tamper detection using SHA-256 self-referential "
    "hashing across a minimum of 200 adversarial tamper test cases on real IEEE-CIS data.",

    "To dynamically enforce network-level host isolation via a priority-200 OpenFlow "
    "DROP rule installed by the Ryu SDN controller within 4 ms of detecting an "
    "explanation integrity failure.",

    "To validate the system on two real financial datasets — IEEE-CIS Fraud Detection "
    "(590,526 transactions, AUC ≥ 0.95) and UCI South German Credit (1,000 instances, "
    "AUC ≥ 0.80) — and achieve end-to-end audit latency below 1,000 ms at P95.",

    "To provide a technically verifiable compliance mechanism for GDPR Article 22 and "
    "EU AI Act Article 13 through a regulatory replay endpoint that reconstructs the "
    "exact AI explanation for any past decision on demand.",
]
for i, obj in enumerate(objectives, 1):
    bullet(f"O{i}: {obj}")

sub_heading("2.4 Problem Statement")
body(
    "Financial institutions deploying AI models for fraud detection and credit scoring "
    "are legally required to provide meaningful, accurate explanations for automated "
    "decisions that affect individuals. However, no existing technical system ensures "
    "that the explanation provided to a regulator or data subject is the same explanation "
    "that the AI model actually computed at the time of the decision. Existing XAI tools "
    "generate explanations as transient in-memory values with no persistence or "
    "cryptographic integrity guarantee. Existing blockchain audit systems do not capture "
    "per-inference explanations. Existing SDN systems do not respond to AI audit state. "
    "This creates a verifiability gap that exposes financial institutions to regulatory "
    "risk and enables insider manipulation of compliance records.",
    line_spacing=1.15
)
body(
    "Specifically, the problem addressed is: given a high-stakes financial AI decision, "
    "how can a regulator or data subject independently and cryptographically verify that "
    "(a) the explanation provided matches what the model computed at the time of the "
    "decision, (b) the explanation has not been modified since it was recorded, and "
    "(c) any attempt to modify it triggers immediate automated network enforcement? "
    "This project provides the first complete technical solution to all three components "
    "of this problem.",
    line_spacing=1.15
)

sub_heading("2.5 Project Plan")
body(
    "The project was executed over a 16-week research sprint divided into eight phases. "
    "The Gantt chart below summarises the timeline and deliverables.",
    line_spacing=1.15
)

# Gantt table
gantt_data = [
    ("Phase", "Description", "Weeks", "Status"),
    ("1", "Literature Review & Threat Model", "W1–W3", "Completed"),
    ("2", "Architecture & Formal Design", "W2–W4", "Completed"),
    ("3", "Environment Setup (Docker, Mininet, Hardhat)", "W4–W6", "Completed"),
    ("4", "XAI + IPFS Integration", "W6–W8", "Completed"),
    ("5", "Blockchain Smart Contract Integration", "W7–W9", "Completed"),
    ("6", "SDN Dynamic Enforcement", "W9–W11", "Completed"),
    ("7", "Evaluation & Analysis (500-run benchmarks)", "W11–W13", "Completed"),
    ("8", "Manuscript & Report Preparation", "W13–W16", "In Progress"),
]
gantt_tbl = doc.add_table(rows=len(gantt_data), cols=4)
gantt_tbl.style = "Table Grid"
gantt_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
for i, row_data in enumerate(gantt_data):
    for j, cell_text in enumerate(row_data):
        cell = gantt_tbl.rows[i].cells[j]
        p = cell.paragraphs[0]
        run = p.add_run(cell_text)
        set_font(run, size=11, bold=(i == 0))

p = doc.add_paragraph()
run = p.add_run("Fig. 1. Project Gantt Chart")
set_font(run, size=11, italic=True)
p.alignment = WD_ALIGN_PARAGRAPH.CENTER

page_break()

# ─────────────────────────────────────────────────────────────────────────────
# CHAPTER 3 — TECHNICAL SPECIFICATION
# ─────────────────────────────────────────────────────────────────────────────
heading("3. TECHNICAL SPECIFICATION", size=14, upper=True,
        align=WD_ALIGN_PARAGRAPH.LEFT, space_before=0)

sub_heading("3.1 Requirements")

sub_sub_heading("3.1.1 Functional Requirements")
func_reqs = [
    "Fraud Detection Inference: The system shall accept a transaction feature vector "
    "(211 features for IEEE-CIS, 20 features for South German Credit) via a REST API "
    "endpoint (POST /api/v1/infer) and return a binary fraud/default prediction with "
    "a calibrated probability score.",

    "SHAP Explanation Generation: For every inference, the system shall compute SHAP "
    "TreeExplainer attributions for all input features, producing a signed float value "
    "per feature indicating its contribution to the fraud score.",

    "Audit Payload Construction: The system shall build a 17-field JSON audit payload "
    "(schema v2.0.0) including inference_id (UUID), timestamp, input_features_hash "
    "(SHA-256 of raw features), shap_values, prediction, fraud_score, model_version, "
    "model_hash, explainer_version, dataset_snapshot_id, uploader_address, "
    "sdn_enforcement_outcome, and payload_hash (SHA-256 of all preceding fields).",

    "IPFS Storage: The system shall store the full audit payload on IPFS using "
    "content-addressed storage (go-ipfs Kubo v0.27) and return the resulting CID for "
    "on-chain anchoring.",

    "Blockchain Anchoring: The system shall anchor the CID, payload hash, and model "
    "provenance on an Ethereum smart contract (AuditLedger.sol) via a write-once "
    "recordExplanation() transaction. Any attempt to overwrite an existing inferenceId "
    "shall be rejected with an AlreadyRecorded error.",

    "Integrity Verification: The system shall provide a verification endpoint "
    "(POST /api/v1/verify) that retrieves the stored IPFS payload, recomputes the "
    "SHA-256 hash, compares it with the on-chain stored hash, and returns is_valid: "
    "true or false.",

    "Regulatory Replay: The system shall provide a regulatory replay endpoint "
    "(GET /api/v1/audit/{inference_id}) that reconstructs the full original AI "
    "explanation for any recorded inference, supporting GDPR Article 22 compliance.",

    "Dynamic SDN Enforcement: On detection of an integrity failure (is_valid = false), "
    "the system shall automatically send a REST command to the Ryu SDN controller to "
    "install a priority-200 OpenFlow DROP rule blocking all traffic from the offending "
    "host IP address across all connected switches.",

    "SDN Pre-emptive Quarantine: If the fraud probability score meets or exceeds the "
    "quarantine threshold (0.9), the system shall quarantine the client IP at the SDN "
    "layer before writing the audit record.",

    "Model Provenance Registry: The system shall maintain an on-chain model provenance "
    "registry (registerModelVersion) allowing auditors to verify that the model file "
    "hash recorded in an audit record matches the registered hash for that model version.",
]
for req in func_reqs:
    bullet(req)

sub_sub_heading("3.1.2 Non-Functional Requirements")
nfunc_reqs = [
    "Performance: End-to-end audit pipeline latency (inference to blockchain anchor) "
    "shall not exceed 2,000 ms at P95 under normal operating conditions. Measured "
    "result: P95 = 869 ms (n=500).",

    "Tamper Detection Accuracy: Integrity verification shall achieve TPR ≥ 0.99 and "
    "FPR ≤ 0.01 across adversarial tamper test cases. Measured result: TPR = 1.0, "
    "FPR = 0.0 (n=200).",

    "SDN Enforcement Latency: Dynamic OpenFlow rule installation shall complete within "
    "10 ms of the integrity failure signal. Measured result: < 4 ms (REST API "
    "round-trip: 3.471 ms).",

    "Immutability: Once an audit record is written to the blockchain, it shall be "
    "impossible to overwrite or delete it. Enforced by the smart contract's "
    "AlreadyRecorded revert on duplicate inferenceId.",

    "Scalability: The system shall support at least 2,000 audit records per minute "
    "at P50 latency. Measured result: approximately 2,053 records/min.",

    "Reliability: The system shall complete 500 consecutive audit cycles with zero "
    "errors. Measured result: 500/500 (100%) IPFS integrity pass rate.",

    "Cost: On-chain anchoring cost shall not exceed $0.10 per record at standard "
    "mainnet gas prices. Measured result: $0.014 per record (228,519 gas at "
    "20 gwei, ETH = $3,000).",

    "Security: The system shall comply with GDPR Article 22 and EU AI Act Article 13 "
    "by providing cryptographically verifiable, per-inference audit records. Input "
    "features shall be stored as SHA-256 hashes only — raw PII is never persisted.",

    "Maintainability: All system components shall be containerised using Docker Compose "
    "and reproducible from a single setup.sh script. The codebase shall maintain "
    "minimum 70% test coverage across backend modules.",
]
for req in nfunc_reqs:
    bullet(req)

sub_heading("3.2 Feasibility Study")

sub_sub_heading("3.2.1 Technical Feasibility")
body(
    "The project leverages mature, widely-deployed open-source technologies: XGBoost "
    "(v2.0.3) for ML inference, SHAP (v0.45.0) for explainability, go-ipfs Kubo (v0.27) "
    "for decentralised storage, Hardhat and Solidity (0.8.24) for smart contract "
    "development, Web3.py (v7.5.0) for blockchain interaction, Ryu (v4.34) for SDN "
    "control, and Mininet (v2.3.1) for network emulation. All components have active "
    "maintenance communities and extensive documentation. The FastAPI (Python 3.11) "
    "backend integrates all components through clean API boundaries with mock fallbacks "
    "for each external service, ensuring the system degrades gracefully rather than "
    "failing entirely when individual components are unavailable.",
    line_spacing=1.15
)
body(
    "The primary technical constraint is the Mininet SDN environment, which requires a "
    "Linux kernel with Open vSwitch (OVS) support. This was addressed by deploying "
    "Mininet in WSL2 Ubuntu 22.04. Rate-limit meter enforcement (OpenFlow meter bands) "
    "was not testable in the WSL2 environment due to OVS kernel module limitations; "
    "this is documented as an environment constraint and does not affect the core "
    "tamper-detection and enforcement claims.",
    line_spacing=1.15
)

sub_sub_heading("3.2.2 Economic Feasibility")
body(
    "All software components are open-source with no licensing costs. Infrastructure "
    "costs for development and testing are minimal: a standard developer laptop running "
    "Windows 11 with WSL2 Ubuntu 22.04 is sufficient for the full stack. For production "
    "deployment, cloud infrastructure costs (AWS/GCP for the FastAPI backend, IPFS node, "
    "and Hardhat node) are estimated at $50–200/month for a low-volume financial audit "
    "workload. The primary recurring cost is Ethereum gas for on-chain anchoring: at "
    "$0.014 per record and 10,000 daily inferences, the monthly blockchain cost would "
    "be approximately $4,200 — comparable to traditional compliance audit infrastructure "
    "costs while providing far stronger verifiability guarantees.",
    line_spacing=1.15
)

sub_sub_heading("3.2.3 Social Feasibility")
body(
    "The system addresses a genuine social need: individuals denied loans or flagged for "
    "fraud have a legal right to understand why, and to verify that the explanation they "
    "receive is genuine. The project directly implements this right through a regulatory "
    "replay endpoint that reconstructs the exact AI decision rationale on demand. The "
    "system design respects privacy by never storing raw feature values — only SHA-256 "
    "hashes of inputs are persisted, ensuring that sensitive financial data is not "
    "retrievable from the audit trail. The fairness audit conducted on the South German "
    "Credit dataset across eight demographic subgroups demonstrates awareness of "
    "algorithmic bias concerns.",
    line_spacing=1.15
)

sub_heading("3.3 System Specification")

sub_sub_heading("3.3.1 Hardware Specification")
hw_specs = [
    "Processor: Intel Core i5/i7 or equivalent (minimum 4 cores for concurrent "
    "Docker services)",
    "Memory (RAM): Minimum 8 GB; 16 GB recommended for full Docker Compose stack "
    "with Mininet",
    "Storage: Minimum 20 GB free disk space (model files: ~9 GB, Docker images, "
    "IPFS data)",
    "Operating System: Windows 11 with WSL2 Ubuntu 22.04 LTS (for SDN components); "
    "or native Linux",
    "Network: Standard Ethernet/WiFi; no special hardware required (SDN is emulated "
    "in Mininet)",
    "GPU: Not required (XGBoost inference runs on CPU; SHAP TreeExplainer is CPU-bound)",
]
for spec in hw_specs:
    bullet(spec)

sub_sub_heading("3.3.2 Software Specification")
sw_specs = [
    "Operating System: Windows 11 (development host) + WSL2 Ubuntu 22.04 LTS (SDN)",
    "Programming Languages: Python 3.11 (backend, ML, XAI, benchmarks), "
    "Solidity 0.8.24 (smart contracts), JavaScript (Hardhat test suite)",
    "Development Environment: VS Code, Jupyter Notebook (ml_evidence.ipynb)",
    "ML & XAI Libraries: XGBoost 2.0.3, scikit-learn 1.4.2, SHAP 0.45.0, "
    "LIME 0.2, NumPy, Pandas",
    "Backend Framework: FastAPI (Python), Uvicorn ASGI server",
    "Blockchain: Solidity 0.8.24, Hardhat 2.28.6, Web3.py 7.5.0, "
    "Ethereum (local Hardhat node / Sepolia testnet)",
    "Decentralised Storage: IPFS go-ipfs Kubo v0.27, ipfshttpclient",
    "SDN: Ryu 4.34 (OpenFlow 1.3 controller), Mininet 2.3.1, "
    "Open vSwitch (Ubuntu)",
    "Infrastructure: Docker Compose v2, Docker Engine 24+",
    "Testing: pytest 8.1.1 (41 Python tests, 87% coverage), "
    "Hardhat Mocha/Chai (27 Solidity tests)",
    "Database: No external database; blockchain serves as the immutable record store; "
    "IPFS for payload storage",
]
for spec in sw_specs:
    bullet(spec)

page_break()

# ─────────────────────────────────────────────────────────────────────────────
# CHAPTER 4 — DESIGN APPROACH AND DETAILS
# ─────────────────────────────────────────────────────────────────────────────
heading("4. DESIGN APPROACH AND DETAILS", size=14, upper=True,
        align=WD_ALIGN_PARAGRAPH.LEFT, space_before=0)

sub_heading("4.1 System Architecture")
body(
    "The XAI Audit Ledger is a five-component distributed system deployed using Docker "
    "Compose on a private bridge network (172.20.0.0/24). The components and their "
    "interactions are described below.",
    line_spacing=1.15
)

arch_data = [
    ("Component", "Technology", "IP Address", "Role"),
    ("FastAPI Backend", "Python 3.11, FastAPI", "172.20.0.3:8000",
     "Orchestrates inference, SHAP, IPFS, blockchain, and SDN. Main entry point."),
    ("IPFS Node", "go-ipfs Kubo v0.27", "172.20.0.4:5001",
     "Content-addressed off-chain storage for 17-field JSON audit payloads."),
    ("Ethereum Node", "Hardhat / Sepolia", "172.20.0.5:8545",
     "Runs the AuditLedger.sol smart contract for immutable on-chain record anchoring."),
    ("SDN Controller", "Ryu 4.34, OpenFlow 1.3", "172.20.0.2:8080",
     "Manages 3-switch Mininet topology. Installs dynamic DROP rules on integrity failure."),
    ("ML Model", "XGBoost 2.0.3, SHAP 0.45.0", "In-process",
     "Produces fraud predictions and per-inference SHAP explanations."),
]
arch_tbl = doc.add_table(rows=len(arch_data), cols=4)
arch_tbl.style = "Table Grid"
arch_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
for i, row_data in enumerate(arch_data):
    for j, txt in enumerate(row_data):
        cell = arch_tbl.rows[i].cells[j]
        p = cell.paragraphs[0]
        run = p.add_run(txt)
        set_font(run, size=10, bold=(i == 0))
p = doc.add_paragraph()
run = p.add_run("Table 1. System Component Summary")
set_font(run, size=11, italic=True)
p.alignment = WD_ALIGN_PARAGRAPH.CENTER

doc.add_paragraph()
body(
    "The architecture follows a strict dependency order enforced by Docker Compose health "
    "checks: the IPFS node and Ethereum node start first, the smart contract is deployed "
    "by a one-shot deployer container, and the FastAPI backend starts last after both "
    "dependencies are healthy. The Ryu SDN controller runs independently in WSL2 Ubuntu "
    "alongside a Mininet topology of 3 switches and 6 hosts.",
    line_spacing=1.15
)
body(
    "The Mininet topology assigns specific roles to each host: h1 and h2 are authorised "
    "ML clients; h3 hosts the FastAPI server; h4 hosts the IPFS daemon; h5 hosts the "
    "Ethereum node; and h6 is an attacker host used in adversarial enforcement tests. "
    "Three SDN policy tiers govern traffic: static whitelist rules (priority 100) "
    "restrict ML API access to h1 and h2; static IPFS protection rules (priority 100) "
    "restrict IPFS write access to h3; and dynamic block rules (priority 200) are "
    "installed by the integrity verification pipeline when tampering is detected. "
    "Priority 200 unconditionally overrides all static rules.",
    line_spacing=1.15
)

p = doc.add_paragraph()
run = p.add_run(
    "[Fig. 2. System Architecture Diagram — See paper/figures/architecture.pdf]"
)
set_font(run, size=11, italic=True)
p.alignment = WD_ALIGN_PARAGRAPH.CENTER

sub_heading("4.2 Design")

sub_sub_heading("4.2.1 Data Flow Diagram")
body(
    "The primary data flow through the system follows seven sequential stages for each "
    "inference request:",
    line_spacing=1.15
)
dfd_steps = [
    "Client → FastAPI (POST /api/v1/infer): Client submits feature vector as JSON. "
    "FastAPI validates input against Pydantic InferenceRequest schema.",

    "FastAPI → ML Pipeline (pipeline.predict): XGBoost ensemble produces binary "
    "prediction and calibrated fraud probability.",

    "FastAPI → SHAP Explainer (shap_exp.explain): SHAP TreeExplainer computes "
    "signed Shapley values for all features.",

    "FastAPI → SDN Client (sdn.quarantine_host): If fraud score ≥ 0.9, SDN "
    "quarantine is triggered immediately before audit recording.",

    "FastAPI → ML Pipeline (pipeline.build_audit_payload): 17-field JSON payload "
    "assembled; SHA-256 payload_hash computed.",

    "FastAPI → IPFS Client (ipfs.store): Payload serialised and stored on IPFS; "
    "CID returned.",

    "FastAPI → Blockchain Client (blockchain.record_explanation): CID, payload hash, "
    "and model provenance anchored on AuditLedger.sol; transaction hash returned.",
]
for i, step in enumerate(dfd_steps, 1):
    p = doc.add_paragraph()
    run = p.add_run(f"Stage {i}: {step}")
    set_font(run, size=12)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.left_indent = Inches(0.3)

body(
    "For the verification data flow (POST /api/v1/verify): the system retrieves the "
    "on-chain record (CID + stored hash) from Ethereum, fetches the payload from IPFS "
    "using the CID, recomputes the SHA-256 hash, compares it against the stored hash, "
    "and if a mismatch is found, sends a block_host REST command to the Ryu controller.",
    line_spacing=1.15
)
p = doc.add_paragraph()
run = p.add_run(
    "[Fig. 3. Data Flow Diagram — See paper/figures/sequence_diagram.pdf]"
)
set_font(run, size=11, italic=True)
p.alignment = WD_ALIGN_PARAGRAPH.CENTER

sub_sub_heading("4.2.2 Use Case Diagram")
body(
    "The system has four primary actors and eight use cases:",
    line_spacing=1.15
)
uc_data = [
    ("Actor", "Use Case", "Description"),
    ("Bank Client (h1/h2)", "Submit Transaction",
     "Sends feature vector for fraud prediction via POST /api/v1/infer"),
    ("Bank Client", "Receive Explanation",
     "Receives prediction, SHAP values, CID, and transaction hash in response"),
    ("Regulator/Auditor", "Verify Audit Record",
     "Calls POST /api/v1/verify to confirm explanation integrity"),
    ("Regulator/Auditor", "Replay AI Decision",
     "Calls GET /api/v1/audit/{id} to retrieve full original explanation"),
    ("SDN Controller (Ryu)", "Enforce Network Policy",
     "Installs OpenFlow DROP rules on integrity failure or high fraud score"),
    ("System (automated)", "Store Payload on IPFS",
     "Serialises and stores audit payload; receives CID"),
    ("System (automated)", "Anchor Hash on Blockchain",
     "Calls recordExplanation() on AuditLedger.sol with CID and hash"),
    ("Contract Owner", "Register Model Version",
     "Calls registerModelVersion() to record model file hash in provenance registry"),
]
uc_tbl = doc.add_table(rows=len(uc_data), cols=3)
uc_tbl.style = "Table Grid"
uc_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
for i, row_data in enumerate(uc_data):
    for j, txt in enumerate(row_data):
        cell = uc_tbl.rows[i].cells[j]
        p = cell.paragraphs[0]
        run = p.add_run(txt)
        set_font(run, size=10, bold=(i == 0))
p = doc.add_paragraph()
run = p.add_run("Table 2. Use Case Summary")
set_font(run, size=11, italic=True)
p.alignment = WD_ALIGN_PARAGRAPH.CENTER

sub_sub_heading("4.2.3 Class Diagram")
body(
    "The backend follows a layered architecture with strict separation of concerns. "
    "The primary classes and their relationships are as follows:",
    line_spacing=1.15
)
class_data = [
    ("Class", "Module", "Key Methods", "Depends On"),
    ("MLPipeline", "ml/pipeline.py",
     "predict(), build_audit_payload(), _load_ieee_cis_ensemble()",
     "XGBoost, scikit-learn, hashlib"),
    ("SHAPExplainer", "xai/explainer.py",
     "explain(), _get_explainer()",
     "shap.TreeExplainer, MLPipeline"),
    ("LIMEExplainer", "xai/explainer.py",
     "explain(), _get_explainer()",
     "lime.LimeTabularExplainer, MLPipeline"),
    ("IPFSClient", "ipfs_client/client.py",
     "store(), retrieve()",
     "ipfshttpclient / _MockIPFSClient"),
    ("BlockchainClient", "web3_client/client.py",
     "record_explanation(), verify_integrity(), get_audit_record()",
     "web3.Web3, AuditLedger ABI"),
    ("SDNControllerClient", "sdn_client/client.py",
     "block_host(), quarantine_host(), unblock_host()",
     "httpx (REST to Ryu)"),
    ("AuditLedger", "contracts/AuditLedger.sol",
     "recordExplanation(), verifyIntegrity(), getAuditRecord()",
     "Ethereum EVM"),
]
cls_tbl = doc.add_table(rows=len(class_data), cols=4)
cls_tbl.style = "Table Grid"
cls_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
for i, row_data in enumerate(class_data):
    for j, txt in enumerate(row_data):
        cell = cls_tbl.rows[i].cells[j]
        p = cell.paragraphs[0]
        run = p.add_run(txt)
        set_font(run, size=10, bold=(i == 0))
p = doc.add_paragraph()
run = p.add_run("Table 3. Class Summary")
set_font(run, size=11, italic=True)
p.alignment = WD_ALIGN_PARAGRAPH.CENTER

body(
    "The routes.py module (APIRouter) acts as the sole orchestrator — it is the only "
    "module that holds references to all client classes. All other modules are "
    "independently testable with no cross-module dependencies, enabling the 87% "
    "backend test coverage achieved.",
    line_spacing=1.15
)

sub_sub_heading("4.2.4 Sequence Diagram")
body(
    "The full inference-to-audit sequence involves seven participants: Client, FastAPI, "
    "MLPipeline, SHAPExplainer, IPFSClient, BlockchainClient, and SDNControllerClient. "
    "The sequence is as follows:",
    line_spacing=1.15
)
seq_steps = [
    "Client → FastAPI: POST /infer {features}",
    "FastAPI → MLPipeline: predict(features) → (prediction, proba)",
    "FastAPI → SHAPExplainer: explain(features) → {feature: shap_value}",
    "FastAPI → SDNControllerClient: quarantine_host(ip, proba) [if proba ≥ 0.9]",
    "FastAPI → MLPipeline: build_audit_payload(...) → payload with payload_hash",
    "FastAPI → IPFSClient: store(payload) → CID",
    "FastAPI → BlockchainClient: record_explanation(id, CID, hash, ...) → tx_hash",
    "FastAPI → Client: InferenceResponse {inference_id, prediction, shap_values, "
    "cid, tx_hash, payload_hash}",
    "",
    "Verification sequence:",
    "Client → FastAPI: POST /verify {inference_id}",
    "FastAPI → BlockchainClient: get_audit_record(id) → {cid, stored_hash}",
    "FastAPI → IPFSClient: retrieve(cid) → payload",
    "FastAPI → BlockchainClient: verify_integrity(id, payload) → is_valid",
    "FastAPI → SDNControllerClient: block_host(ip) [if is_valid = false]",
    "FastAPI → Client: VerifyResponse {is_valid, stored_hash, cid}",
]
for step in seq_steps:
    if step == "":
        doc.add_paragraph()
    else:
        p = doc.add_paragraph()
        run = p.add_run(f"  {step}")
        set_font(run, size=12)
        p.paragraph_format.left_indent = Inches(0.3)
        p.paragraph_format.space_after = Pt(2)

p = doc.add_paragraph()
run = p.add_run(
    "[Fig. 4. Sequence Diagram — See paper/figures/sequence_diagram.pdf]"
)
set_font(run, size=11, italic=True)
p.alignment = WD_ALIGN_PARAGRAPH.CENTER

page_break()

# ─────────────────────────────────────────────────────────────────────────────
# CHAPTER 5 — REFERENCES
# ─────────────────────────────────────────────────────────────────────────────
heading("5. REFERENCES", size=14, upper=True,
        align=WD_ALIGN_PARAGRAPH.LEFT, space_before=0)

sub_heading("Journals (IEEE Format):", size=12, bold=True)
journals = [
    "S. M. Lundberg and S.-I. Lee, \"A unified approach to interpreting model "
    "predictions,\" in Proc. Conf. Neural Information Processing Systems (NeurIPS), "
    "Montreal, Canada, 2017.",

    "M. T. Ribeiro, S. Singh, and C. Guestrin, \"'Why should I trust you?': Explaining "
    "the predictions of any classifier,\" in Proc. ACM SIGKDD Int. Conf. Knowledge "
    "Discovery and Data Mining, San Francisco, CA, 2016, pp. 1135–1144. "
    "DOI: 10.1145/2939672.2939778",

    "S. M. Lundberg et al., \"From local explanations to global understanding with "
    "explainable AI for trees,\" Nature Machine Intelligence, vol. 2, pp. 56–67, "
    "Jan. 2020. DOI: 10.1038/s42256-019-0138-9",

    "R. Xu et al., \"Blockchain-based IPFS for decentralized data provenance in IoT,\" "
    "IEEE Internet of Things J., vol. 9, no. 8, pp. 5899–5912, Apr. 2022. "
    "DOI: 10.1109/JIOT.2021.3103435",

    "D. Slack, S. Hilgard, E. Jia, S. Singh, and H. Lakkaraju, \"Fooling LIME and "
    "SHAP: Adversarial attacks on post hoc explanation methods,\" in Proc. AAAI/ACM "
    "AIES, New York, 2020, pp. 180–186.",

    "A. D. Selbst and J. Powles, \"Meaningful information and the right to "
    "explanation,\" Int. Data Privacy Law, vol. 7, no. 4, pp. 233–242, Nov. 2017. "
    "DOI: 10.1093/idpl/ipx022",

    "A. B. Arrieta et al., \"Explainable Artificial Intelligence (XAI): Concepts, "
    "taxonomies, opportunities and challenges toward responsible AI,\" Information "
    "Fusion, vol. 58, pp. 82–115, Jun. 2020. DOI: 10.1016/j.inffus.2019.12.012",

    "J. Liang et al., \"ProvChain: A blockchain-based data provenance architecture in "
    "cloud environment with enhanced privacy and availability,\" in Proc. IEEE/ACM "
    "CCGrid, Madrid, 2017. DOI: 10.1109/CCGRID.2017.8",

    "S. Zavrak and M. Iskefiyeli, \"Flow-based intrusion detection on software-defined "
    "networks: a multivariate time series anomaly detection approach,\" Neural Comput. "
    "Appl., 2023. DOI: 10.1007/s00521-023-08376-5",

    "J. Cerneviciene and A. Kabasinskas, \"Explainable artificial intelligence in "
    "finance: a systematic literature review,\" AI Review, 2024. "
    "DOI: 10.1007/s10462-024-10854-8",

    "P. Hajek, V. Henriques, and R. Henriques, \"Fraud detection in mobile payment "
    "using XGBoost,\" Information Systems Frontiers, 2023. "
    "DOI: 10.1007/s10796-022-10346-6",

    "A. D. Azaria, A. Ekblaw, T. Vieira, and A. Lippman, \"MedRec: Using blockchain "
    "for medical data access and permission management,\" in Proc. IEEE Int. Conf. "
    "Open and Big Data (OBD), Vienna, 2016. DOI: 10.1109/OBD.2016.11",
]
for i, ref in enumerate(journals, 1):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.4)
    p.paragraph_format.first_line_indent = Inches(-0.4)
    p.paragraph_format.space_after = Pt(4)
    run = p.add_run(f"[{i}] {ref}")
    set_font(run, size=11)

sub_heading("Patents:", size=12, bold=True)
patents = [
    "IBM Corp., \"Blockchain-based model governance and auditable monitoring of "
    "machine learning models,\" U.S. Patent Application US20240267239A1, Aug. 2024.",

    "NEC Corp., \"Communication apparatus, system, method, and non-transitory "
    "computer-readable medium,\" U.S. Patent 10,649,847 B2, May 2020.",
]
for i, ref in enumerate(patents, 1):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.4)
    p.paragraph_format.first_line_indent = Inches(-0.4)
    p.paragraph_format.space_after = Pt(4)
    run = p.add_run(f"[P{i}] {ref}")
    set_font(run, size=11)

sub_heading("Regulatory Documents:", size=12, bold=True)
regs = [
    "European Parliament and Council, General Data Protection Regulation (GDPR), "
    "Regulation (EU) 2016/679, Article 22 (Automated Individual Decision-Making), "
    "Apr. 2016.",

    "European Commission, \"Proposal for a Regulation Laying Down Harmonised Rules "
    "on Artificial Intelligence (AI Act),\" COM(2021) 206 final, Article 13 "
    "(Transparency for High-Risk AI Systems), 2024.",
]
for i, ref in enumerate(regs, 1):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.4)
    p.paragraph_format.first_line_indent = Inches(-0.4)
    p.paragraph_format.space_after = Pt(4)
    run = p.add_run(f"[R{i}] {ref}")
    set_font(run, size=11)

sub_heading("Web Links:", size=12, bold=True)
web_links = [
    "IEEE-CIS Fraud Detection Dataset: https://www.kaggle.com/c/ieee-fraud-detection",
    "UCI South German Credit Dataset: https://archive.ics.uci.edu/dataset/573/south+german+credit",
    "IPFS Documentation: https://docs.ipfs.tech/",
    "Hardhat Ethereum Development: https://hardhat.org/docs",
    "Ryu SDN Controller: https://ryu-sdn.org/",
    "SHAP Library: https://shap.readthedocs.io/",
    "Mininet Network Emulator: http://mininet.org/",
]
for i, ref in enumerate(web_links, 1):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.4)
    p.paragraph_format.space_after = Pt(3)
    run = p.add_run(f"{i}. {ref}")
    set_font(run, size=11)

# ── Save ──────────────────────────────────────────────────────────────────────
output_path = os.path.join(
    os.path.dirname(__file__), "..",
    "BCSE497J_Project_Report_Bistrit_Koirala.docx"
)
doc.save(output_path)
print(f"Saved: {os.path.abspath(output_path)}")
