"""
generate_diagrams.py
====================
Generates all 6 diagrams as PNG files inside figures/

Diagrams produced:
  1. gantt_chart.png          - Project timeline (8 phases, 16 weeks)
  2. system_architecture.png  - 5-component distributed system
  3. data_flow_diagram.png    - 7-stage inference pipeline + verification flow
  4. use_case_diagram.png     - 4 actors, 8 use cases
  5. class_diagram.png        - 7 classes with methods and dependencies
  6. sequence_diagram.png     - Full inference-to-audit sequence

Run:
    python scripts/reporting/generate_diagrams.py
"""

import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.patches as mpl_patches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np

OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "figures")
os.makedirs(OUT_DIR, exist_ok=True)

# ── colour palette ────────────────────────────────────────────────────────────
NAVY    = "#001F5B"
TEAL    = "#00A699"
WHITE   = "#FFFFFF"
LGRAY   = "#EEF2F7"
MGRAY   = "#C5D0DE"
DGRAY   = "#333333"
AMBER   = "#E6A817"
GREEN   = "#1A7A3C"
RED     = "#C0392B"
PURPLE  = "#6C3483"
ORANGE  = "#D35400"
BLUE2   = "#2E86C1"

def save(fig, name):
    path = os.path.join(OUT_DIR, name)
    fig.savefig(path, dpi=180, bbox_inches="tight",
                facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"  Saved: {path}")


# ══════════════════════════════════════════════════════════════════════════════
# 1. GANTT CHART
# ══════════════════════════════════════════════════════════════════════════════
def gantt_chart():
    fig, ax = plt.subplots(figsize=(14, 6))
    fig.patch.set_facecolor(WHITE)
    ax.set_facecolor(LGRAY)

    phases = [
        ("Phase 1: Literature Review & Threat Model",   1,  3, GREEN),
        ("Phase 2: Architecture & Formal Design",        2,  4, TEAL),
        ("Phase 3: Environment Setup",                   4,  6, BLUE2),
        ("Phase 4: XAI + IPFS Integration",              6,  8, PURPLE),
        ("Phase 5: Blockchain Smart Contract",           7,  9, AMBER),
        ("Phase 6: SDN Dynamic Enforcement",             9, 11, ORANGE),
        ("Phase 7: Evaluation & Analysis",              11, 13, RED),
        ("Phase 8: Manuscript & Report",                13, 16, MGRAY),
    ]

    y_positions = list(range(len(phases)))
    bar_height  = 0.55

    for i, (label, start, end, color) in enumerate(phases):
        y = len(phases) - 1 - i
        ax.barh(y, end - start, left=start, height=bar_height,
                color=color, edgecolor=NAVY, linewidth=0.8, zorder=3)
        ax.text(start + (end - start) / 2, y,
                f"W{start}–W{end}", ha="center", va="center",
                fontsize=7.5, color=WHITE, fontweight="bold", zorder=4)

    ax.set_yticks(y_positions)
    ax.set_yticklabels(
        [p[0] for p in reversed(phases)],
        fontsize=8.5, color=DGRAY
    )
    ax.set_xticks(range(1, 17))
    ax.set_xticklabels([f"W{i}" for i in range(1, 17)],
                       fontsize=8, color=DGRAY)
    ax.set_xlim(0.5, 16.5)
    ax.set_xlabel("Project Weeks", fontsize=10, color=DGRAY, labelpad=8)
    ax.set_title("Fig. 1  Project Gantt Chart — XAI Audit Ledger (16 Weeks)",
                 fontsize=12, fontweight="bold", color=NAVY, pad=14)

    ax.axvline(x=13, color=RED, linestyle="--", linewidth=1.2,
               alpha=0.6, zorder=2)
    ax.text(13.1, -0.7, "Report\nSubmission", fontsize=7,
            color=RED, va="top")

    for spine in ax.spines.values():
        spine.set_edgecolor(MGRAY)
    ax.grid(axis="x", color=MGRAY, linewidth=0.5, zorder=1)

    status_patches = [
        mpatches.Patch(color=GREEN,  label="Completed"),
        mpatches.Patch(color=MGRAY,  label="In Progress"),
    ]
    ax.legend(handles=status_patches, loc="lower right",
              fontsize=8, framealpha=0.9)

    plt.tight_layout()
    save(fig, "gantt_chart.png")


# ══════════════════════════════════════════════════════════════════════════════
# 2. SYSTEM ARCHITECTURE
# ══════════════════════════════════════════════════════════════════════════════
def system_architecture():
    fig, ax = plt.subplots(figsize=(14, 8))
    fig.patch.set_facecolor(WHITE)
    ax.set_facecolor(WHITE)
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 8)
    ax.axis("off")

    ax.text(7, 7.6, "Fig. 2  System Architecture — XAI Audit Ledger",
            ha="center", va="center", fontsize=13,
            fontweight="bold", color=NAVY)

    def box(x, y, w, h, title, subtitle, ip, color):
        rect = FancyBboxPatch((x, y), w, h,
                              boxstyle="round,pad=0.08",
                              facecolor=color, edgecolor=NAVY,
                              linewidth=1.5, zorder=3)
        ax.add_patch(rect)
        ax.text(x + w/2, y + h - 0.22, title,
                ha="center", va="top", fontsize=9,
                fontweight="bold", color=WHITE, zorder=4)
        ax.text(x + w/2, y + h/2 - 0.05, subtitle,
                ha="center", va="center", fontsize=7.5,
                color=WHITE, zorder=4, style="italic")
        ax.text(x + w/2, y + 0.2, ip,
                ha="center", va="bottom", fontsize=7,
                color=WHITE, alpha=0.85, zorder=4)

    # Client box (left)
    box(0.3, 3.2, 2.0, 1.4,
        "Bank Client", "h1 / h2\nML API Consumer",
        "10.0.0.1 / 10.0.0.2", BLUE2)

    # FastAPI (centre)
    box(3.5, 2.8, 2.8, 2.2,
        "FastAPI Backend", "Python 3.11\nroutes.py — Orchestrator",
        "172.20.0.3:8000", NAVY)

    # Inside FastAPI — sub-components
    for i, (lbl, col) in enumerate([
        ("MLPipeline\n(XGBoost)", GREEN),
        ("SHAPExplainer", PURPLE),
        ("LIMEExplainer", ORANGE),
    ]):
        bx = FancyBboxPatch((3.65 + i*0.88, 2.95), 0.78, 0.55,
                            boxstyle="round,pad=0.04",
                            facecolor=col, edgecolor=WHITE,
                            linewidth=0.8, zorder=5)
        ax.add_patch(bx)
        ax.text(3.65 + i*0.88 + 0.39, 3.225, lbl,
                ha="center", va="center", fontsize=6,
                color=WHITE, fontweight="bold", zorder=6)

    # IPFS
    box(7.5, 5.0, 2.2, 1.4,
        "IPFS Node", "go-ipfs Kubo v0.27\nContent-Addressed Storage",
        "172.20.0.4:5001", TEAL)

    # Ethereum
    box(7.5, 2.8, 2.2, 1.6,
        "Ethereum Node", "Hardhat / Sepolia\nAuditLedger.sol",
        "172.20.0.5:8545", AMBER)

    # SDN Controller
    box(10.8, 2.8, 2.8, 1.4,
        "Ryu SDN Controller", "OpenFlow 1.3\nMininet 3-switch topology",
        "172.20.0.2:8080", RED)

    # Switches row
    for i, sw in enumerate(["s1", "s2", "s3"]):
        bx = FancyBboxPatch((10.9 + i*0.82, 1.4), 0.72, 0.7,
                            boxstyle="round,pad=0.05",
                            facecolor=RED, edgecolor=WHITE,
                            linewidth=0.8, alpha=0.7, zorder=3)
        ax.add_patch(bx)
        ax.text(10.9 + i*0.82 + 0.36, 1.75, sw,
                ha="center", va="center", fontsize=8,
                color=WHITE, fontweight="bold", zorder=4)
        ax.annotate("", xy=(10.9 + i*0.82 + 0.36, 2.78),
                    xytext=(10.9 + i*0.82 + 0.36, 2.12),
                    arrowprops=dict(arrowstyle="-|>", color=RED,
                                   lw=1.2), zorder=5)

    # Arrows
    arrows = [
        # client → fastapi
        ((2.32, 3.9), (3.5, 3.9), "POST /infer", BLUE2),
        # fastapi → ipfs
        ((6.3, 4.5), (7.5, 5.4), "store(payload)", TEAL),
        # fastapi → ethereum
        ((6.3, 3.6), (7.5, 3.6), "recordExplanation()", AMBER),
        # fastapi → sdn
        ((6.3, 3.1), (10.8, 3.1), "block_host()", RED),
        # ipfs → fastapi (retrieve)
        ((7.5, 5.15), (6.3, 4.3), "retrieve(cid)", TEAL),
    ]
    for (x1, y1), (x2, y2), label, color in arrows:
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="-|>", color=color,
                                   lw=1.5, connectionstyle="arc3,rad=0.0"),
                    zorder=6)
        mx, my = (x1+x2)/2, (y1+y2)/2 + 0.15
        ax.text(mx, my, label, ha="center", va="bottom",
                fontsize=7, color=color, fontweight="bold", zorder=7)

    # Docker network label
    rect_net = FancyBboxPatch((3.3, 0.9), 10.1, 6.4,
                              boxstyle="round,pad=0.1",
                              facecolor="none", edgecolor=MGRAY,
                              linewidth=1.5, linestyle="--", zorder=1)
    ax.add_patch(rect_net)
    ax.text(3.5, 1.05, "Docker Network: 172.20.0.0/24",
            ha="left", va="bottom", fontsize=7.5,
            color=MGRAY, style="italic")

    plt.tight_layout()
    save(fig, "system_architecture.png")


# ══════════════════════════════════════════════════════════════════════════════
# 3. DATA FLOW DIAGRAM
# ══════════════════════════════════════════════════════════════════════════════
def data_flow_diagram():
    fig, axes = plt.subplots(1, 2, figsize=(16, 7))
    fig.patch.set_facecolor(WHITE)
    fig.suptitle("Fig. 3  Data Flow Diagram — Inference & Verification Flows",
                 fontsize=12, fontweight="bold", color=NAVY, y=0.98)

    # ── LEFT: Inference flow ──────────────────────────────────────────────────
    ax = axes[0]
    ax.set_facecolor(LGRAY)
    ax.set_xlim(0, 6)
    ax.set_ylim(0, 10)
    ax.axis("off")
    ax.set_title("Inference Flow  (POST /api/v1/infer)",
                 fontsize=10, color=NAVY, pad=8, fontweight="bold")

    stages = [
        ("1", "Client",              "Feature vector JSON",       BLUE2),
        ("2", "FastAPI /infer",      "Validate InferenceRequest", NAVY),
        ("3", "XGBoost MLPipeline",  "prediction, fraud_score",   GREEN),
        ("4", "SHAP TreeExplainer",  "shap_values dict",          PURPLE),
        ("5", "Build Audit Payload", "17-field JSON + SHA-256",   AMBER),
        ("6", "IPFS Store",          "Returns CID",               TEAL),
        ("7", "AuditLedger.sol",     "tx_hash (write-once)",      ORANGE),
    ]

    box_h = 0.75
    gap   = 0.48
    total = len(stages)
    start_y = 9.0

    for i, (num, title, output, color) in enumerate(stages):
        y = start_y - i * (box_h + gap)
        rect = FancyBboxPatch((0.4, y), 5.2, box_h,
                              boxstyle="round,pad=0.07",
                              facecolor=color, edgecolor=NAVY,
                              linewidth=1.2, zorder=3)
        ax.add_patch(rect)
        ax.text(0.85, y + box_h/2, f"Step {num}",
                ha="left", va="center", fontsize=8,
                fontweight="bold", color=WHITE, zorder=4)
        ax.text(3.0, y + box_h*0.65, title,
                ha="center", va="center", fontsize=8.5,
                fontweight="bold", color=WHITE, zorder=4)
        ax.text(3.0, y + box_h*0.28, f"→ {output}",
                ha="center", va="center", fontsize=7,
                color=WHITE, style="italic", zorder=4)

        if i < total - 1:
            ay = y - gap * 0.45
            ax.annotate("", xy=(3.0, ay + 0.02),
                        xytext=(3.0, y - 0.02),
                        arrowprops=dict(arrowstyle="-|>",
                                        color=DGRAY, lw=1.5),
                        zorder=5)

    # SDN branch from step 5
    branch_y = start_y - 3 * (box_h + gap) + box_h/2
    ax.annotate("", xy=(5.8, branch_y - 0.6),
                xytext=(5.6, branch_y),
                arrowprops=dict(arrowstyle="-|>", color=RED, lw=1.3),
                zorder=5)
    sdn_box = FancyBboxPatch((4.5, branch_y - 1.3), 1.4, 0.65,
                             boxstyle="round,pad=0.06",
                             facecolor=RED, edgecolor=NAVY,
                             linewidth=1.0, zorder=3)
    ax.add_patch(sdn_box)
    ax.text(5.2, branch_y - 0.975, "SDN\nQuarantine",
            ha="center", va="center", fontsize=6.5,
            color=WHITE, fontweight="bold", zorder=4)
    ax.text(5.2, branch_y - 0.2, "if score≥0.9",
            ha="center", va="bottom", fontsize=6.5,
            color=RED, zorder=4)

    # ── RIGHT: Verification flow ──────────────────────────────────────────────
    ax2 = axes[1]
    ax2.set_facecolor(LGRAY)
    ax2.set_xlim(0, 6)
    ax2.set_ylim(0, 10)
    ax2.axis("off")
    ax2.set_title("Verification Flow  (POST /api/v1/verify)",
                  fontsize=10, color=NAVY, pad=8, fontweight="bold")

    vstages = [
        ("1", "Client",              "inference_id",              BLUE2),
        ("2", "AuditLedger.sol",     "stored CID + hash",         AMBER),
        ("3", "IPFS Retrieve",       "full 17-field payload",     TEAL),
        ("4", "Recompute SHA-256",   "computed hash",             PURPLE),
        ("5", "Compare Hashes",      "is_valid: True / False",    GREEN),
    ]

    for i, (num, title, output, color) in enumerate(vstages):
        y = start_y - i * (box_h + gap)
        rect = FancyBboxPatch((0.4, y), 5.2, box_h,
                              boxstyle="round,pad=0.07",
                              facecolor=color, edgecolor=NAVY,
                              linewidth=1.2, zorder=3)
        ax2.add_patch(rect)
        ax2.text(0.85, y + box_h/2, f"Step {num}",
                 ha="left", va="center", fontsize=8,
                 fontweight="bold", color=WHITE, zorder=4)
        ax2.text(3.0, y + box_h*0.65, title,
                 ha="center", va="center", fontsize=8.5,
                 fontweight="bold", color=WHITE, zorder=4)
        ax2.text(3.0, y + box_h*0.28, f"→ {output}",
                 ha="center", va="center", fontsize=7,
                 color=WHITE, style="italic", zorder=4)
        if i < len(vstages) - 1:
            ay = y - gap * 0.45
            ax2.annotate("", xy=(3.0, ay + 0.02),
                         xytext=(3.0, y - 0.02),
                         arrowprops=dict(arrowstyle="-|>",
                                         color=DGRAY, lw=1.5),
                         zorder=5)

    # Pass branch
    pass_y = start_y - 4 * (box_h + gap) + box_h/2
    ax2.annotate("", xy=(1.5, pass_y - 1.1),
                 xytext=(1.8, pass_y - 0.02),
                 arrowprops=dict(arrowstyle="-|>", color=GREEN, lw=1.3))
    p_box = FancyBboxPatch((0.4, pass_y - 1.75), 1.8, 0.62,
                           boxstyle="round,pad=0.06",
                           facecolor=GREEN, edgecolor=NAVY,
                           linewidth=1.0, zorder=3)
    ax2.add_patch(p_box)
    ax2.text(1.3, pass_y - 1.44, "PASS\nReturn is_valid=True",
             ha="center", va="center", fontsize=6.5,
             color=WHITE, fontweight="bold", zorder=4)

    # Fail branch
    ax2.annotate("", xy=(4.5, pass_y - 1.1),
                 xytext=(4.2, pass_y - 0.02),
                 arrowprops=dict(arrowstyle="-|>", color=RED, lw=1.3))
    f_box = FancyBboxPatch((3.8, pass_y - 1.75), 1.8, 0.62,
                           boxstyle="round,pad=0.06",
                           facecolor=RED, edgecolor=NAVY,
                           linewidth=1.0, zorder=3)
    ax2.add_patch(f_box)
    ax2.text(4.7, pass_y - 1.44, "FAIL\nSDN block_host()",
             ha="center", va="center", fontsize=6.5,
             color=WHITE, fontweight="bold", zorder=4)

    plt.tight_layout()
    save(fig, "data_flow_diagram.png")


# ══════════════════════════════════════════════════════════════════════════════
# 4. USE CASE DIAGRAM
# ══════════════════════════════════════════════════════════════════════════════
def use_case_diagram():
    fig, ax = plt.subplots(figsize=(14, 9))
    fig.patch.set_facecolor(WHITE)
    ax.set_facecolor(WHITE)
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 9)
    ax.axis("off")

    ax.text(7, 8.7, "Fig. 4  Use Case Diagram — XAI Audit Ledger",
            ha="center", fontsize=13, fontweight="bold", color=NAVY)

    # System boundary
    sys_rect = FancyBboxPatch((3.0, 0.5), 8.0, 7.8,
                              boxstyle="round,pad=0.1",
                              facecolor=LGRAY, edgecolor=NAVY,
                              linewidth=2, zorder=1)
    ax.add_patch(sys_rect)
    ax.text(7.0, 8.1, "XAI Audit Ledger System",
            ha="center", fontsize=10, color=NAVY,
            fontweight="bold", style="italic")

    def actor(x, y, label, color=DGRAY):
        # head
        head = plt.Circle((x, y + 0.55), 0.22, color=color,
                           zorder=4, fill=True)
        ax.add_patch(head)
        # body
        ax.plot([x, x], [y + 0.33, y - 0.15], color=color, lw=2, zorder=4)
        # arms
        ax.plot([x - 0.3, x + 0.3], [y + 0.1, y + 0.1],
                color=color, lw=2, zorder=4)
        # legs
        ax.plot([x, x - 0.25], [y - 0.15, y - 0.55],
                color=color, lw=2, zorder=4)
        ax.plot([x, x + 0.25], [y - 0.15, y - 0.55],
                color=color, lw=2, zorder=4)
        ax.text(x, y - 0.78, label, ha="center", fontsize=8,
                color=color, fontweight="bold")

    def usecase(x, y, label, color=NAVY, w=2.6, h=0.52):
        ellipse = mpl_patches.Ellipse((x, y), w, h,
                                      facecolor=color, edgecolor=DGRAY,
                                      linewidth=1.2, zorder=3)
        ax.add_patch(ellipse)
        ax.text(x, y, label, ha="center", va="center",
                fontsize=7.5, color=WHITE, fontweight="bold", zorder=4,
                wrap=True)

    def arrow(x1, y1, x2, y2):
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="-", color=MGRAY, lw=1.2),
                    zorder=2)

    # Actors
    actor(1.3, 5.8, "Bank Client\n(h1/h2)", BLUE2)
    actor(1.3, 2.8, "Regulator /\nAuditor", GREEN)
    actor(12.7, 5.8, "SDN Controller\n(Ryu)", RED)
    actor(12.7, 2.8, "Contract\nOwner", AMBER)

    # Use cases
    uc_data = [
        (7.0, 7.2, "Submit Transaction\n(POST /api/v1/infer)",         NAVY),
        (5.0, 6.0, "Receive Explanation\n(shap_values, cid, tx_hash)", BLUE2),
        (9.2, 6.0, "SDN Quarantine\n(fraud_score ≥ 0.9)",              RED),
        (5.0, 4.4, "Verify Audit Record\n(POST /api/v1/verify)",       GREEN),
        (9.2, 4.4, "Enforce Network Policy\n(block_host)",             RED),
        (5.0, 2.8, "Regulatory Replay\n(GET /api/v1/audit/{id})",      PURPLE),
        (9.2, 2.8, "Store Payload on IPFS\n(ipfs.store)",              TEAL),
        (7.0, 1.4, "Register Model Version\n(registerModelVersion)",   AMBER),
    ]
    for x, y, lbl, col in uc_data:
        usecase(x, y, lbl, col)

    # Connections — Bank Client
    for ux, uy in [(7.0, 7.2), (5.0, 6.0)]:
        arrow(2.0, 5.8, ux - 1.3, uy)

    # Connections — Regulator
    for ux, uy in [(5.0, 4.4), (5.0, 2.8)]:
        arrow(2.0, 2.8, ux - 1.3, uy)

    # Connections — SDN Controller
    for ux, uy in [(9.2, 6.0), (9.2, 4.4)]:
        arrow(12.0, 5.8, ux + 1.3, uy)

    # Connections — Contract Owner
    arrow(12.0, 2.8, 9.2 + 1.3, 2.8)
    arrow(12.0, 2.8, 7.0 + 1.3, 1.4)

    # System auto connections
    arrow(5.0, 6.0 - 0.26, 9.2 - 1.3, 4.4 + 0.26)
    arrow(5.0, 4.4 - 0.26, 9.2 - 1.3, 2.8 + 0.26)

    plt.tight_layout()
    save(fig, "use_case_diagram.png")


# ══════════════════════════════════════════════════════════════════════════════
# 5. CLASS DIAGRAM
# ══════════════════════════════════════════════════════════════════════════════
def class_diagram():
    fig, ax = plt.subplots(figsize=(16, 10))
    fig.patch.set_facecolor(WHITE)
    ax.set_facecolor(WHITE)
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 10)
    ax.axis("off")

    ax.text(8, 9.7, "Fig. 5  Class Diagram — XAI Audit Ledger Backend",
            ha="center", fontsize=13, fontweight="bold", color=NAVY)

    def cls_box(x, y, name, module, methods, depends, color, w=3.4, h=None):
        line_h  = 0.28
        n_lines = len(methods) + len(depends) + 3
        h = h or max(2.0, n_lines * line_h + 0.6)

        # header
        header = FancyBboxPatch((x, y + h - 0.55), w, 0.55,
                                boxstyle="square,pad=0.0",
                                facecolor=color, edgecolor=NAVY,
                                linewidth=1.5, zorder=3)
        ax.add_patch(header)
        ax.text(x + w/2, y + h - 0.275, f"«class»  {name}",
                ha="center", va="center", fontsize=8.5,
                fontweight="bold", color=WHITE, zorder=4)

        # body
        body = FancyBboxPatch((x, y), w, h - 0.55,
                              boxstyle="square,pad=0.0",
                              facecolor=LGRAY, edgecolor=NAVY,
                              linewidth=1.5, zorder=3)
        ax.add_patch(body)

        # module
        ax.text(x + 0.12, y + h - 0.7, f"  {module}",
                ha="left", va="top", fontsize=6.5,
                color=MGRAY, style="italic", zorder=4)

        # divider
        cur_y = y + h - 0.95
        ax.plot([x, x + w], [cur_y, cur_y],
                color=MGRAY, lw=0.8, zorder=4)

        # methods
        ax.text(x + 0.12, cur_y - 0.04, "Methods:",
                ha="left", va="top", fontsize=7,
                color=NAVY, fontweight="bold", zorder=4)
        cur_y -= 0.28
        for m in methods:
            ax.text(x + 0.22, cur_y, f"+ {m}",
                    ha="left", va="top", fontsize=7,
                    color=DGRAY, zorder=4)
            cur_y -= line_h

        # divider
        ax.plot([x, x + w], [cur_y + 0.04, cur_y + 0.04],
                color=MGRAY, lw=0.8, zorder=4)

        # depends
        ax.text(x + 0.12, cur_y, "Depends on:",
                ha="left", va="top", fontsize=7,
                color=NAVY, fontweight="bold", zorder=4)
        cur_y -= 0.26
        for d in depends:
            ax.text(x + 0.22, cur_y, f"  {d}",
                    ha="left", va="top", fontsize=6.5,
                    color=PURPLE, zorder=4)
            cur_y -= line_h

    classes = [
        # (x, y, name, module, methods, depends, color)
        (0.2, 5.8,
         "MLPipeline", "ml/pipeline.py",
         ["predict(features)", "build_audit_payload(...)", "_load_ieee_cis_ensemble()"],
         ["XGBoost 2.0.3", "scikit-learn", "hashlib"],
         GREEN),

        (4.1, 5.8,
         "SHAPExplainer", "xai/explainer.py",
         ["explain(features)", "_get_explainer()"],
         ["shap.TreeExplainer", "MLPipeline"],
         PURPLE),

        (7.8, 5.8,
         "LIMEExplainer", "xai/explainer.py",
         ["explain(features)", "_get_explainer()"],
         ["lime.LimeTabularExplainer", "MLPipeline"],
         ORANGE),

        (11.5, 5.8,
         "IPFSClient", "ipfs_client/client.py",
         ["store(payload)", "retrieve(cid)"],
         ["ipfshttpclient", "_MockIPFSClient"],
         TEAL),

        (0.2, 1.8,
         "BlockchainClient", "web3_client/client.py",
         ["record_explanation(...)", "verify_integrity(...)", "get_audit_record(id)"],
         ["web3.Web3", "AuditLedger ABI"],
         AMBER),

        (4.1, 1.8,
         "SDNControllerClient", "sdn_client/client.py",
         ["block_host(ip, id, reason)", "quarantine_host(ip, score)", "unblock_host(ip)"],
         ["httpx (REST to Ryu)"],
         RED),

        (7.8, 1.8,
         "AuditLedger", "contracts/AuditLedger.sol",
         ["recordExplanation(...)", "verifyIntegrity(...)", "getAuditRecord(id)"],
         ["Ethereum EVM", "Solidity 0.8.24"],
         NAVY),

        (11.5, 1.8,
         "APIRouter (routes.py)", "api/routes.py",
         ["infer(request)", "verify(request)", "get_audit(inference_id)"],
         ["All 6 classes above"],
         BLUE2),
    ]

    for args in classes:
        cls_box(*args)

    # Dependency arrows (routes.py → all others)
    routes_cx = 11.5 + 3.4/2
    routes_top_y = 1.8 + 3.5

    for cx, cy, *_ in classes[:-1]:
        tx = cx + 3.4/2
        ty = cy
        ax.annotate("", xy=(tx, ty + 3.3),
                    xytext=(routes_cx, routes_top_y),
                    arrowprops=dict(arrowstyle="-|>",
                                   color=MGRAY, lw=1.0,
                                   linestyle="dashed"),
                    zorder=2)

    # uses label
    ax.text(8.5, 5.2, "uses",
            ha="center", fontsize=7.5, color=MGRAY,
            style="italic", zorder=5)

    plt.tight_layout()
    save(fig, "class_diagram.png")


# ══════════════════════════════════════════════════════════════════════════════
# 6. SEQUENCE DIAGRAM
# ══════════════════════════════════════════════════════════════════════════════
def sequence_diagram():
    fig, ax = plt.subplots(figsize=(16, 10))
    fig.patch.set_facecolor(WHITE)
    ax.set_facecolor(WHITE)
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 10)
    ax.axis("off")

    ax.text(8, 9.75, "Fig. 6  Sequence Diagram — Inference & Verification",
            ha="center", fontsize=13, fontweight="bold", color=NAVY)

    participants = [
        ("Client",          1.2,  BLUE2),
        ("FastAPI",         3.2,  NAVY),
        ("MLPipeline\nSHAP", 5.2, GREEN),
        ("IPFSClient",      7.2,  TEAL),
        ("Blockchain\nClient", 9.4, AMBER),
        ("SDN\nClient",    11.4,  RED),
        ("AuditLedger\n.sol", 13.4, ORANGE),
    ]

    top_y    = 9.3
    box_h    = 0.55
    life_bot = 0.3

    # Participant boxes + lifelines
    for name, x, color in participants:
        rect = FancyBboxPatch((x - 0.65, top_y - box_h),
                              1.3, box_h,
                              boxstyle="round,pad=0.06",
                              facecolor=color, edgecolor=NAVY,
                              linewidth=1.3, zorder=4)
        ax.add_patch(rect)
        ax.text(x, top_y - box_h/2, name,
                ha="center", va="center", fontsize=7,
                fontweight="bold", color=WHITE, zorder=5)
        # lifeline
        ax.plot([x, x], [top_y - box_h, life_bot],
                color=MGRAY, lw=1.0, linestyle="--", zorder=2)

    def msg(y, x1, x2, label, ret=False, color=DGRAY, offset=0.0):
        style = "<-" if ret else "-|>"
        lc    = MGRAY if ret else color
        ax.annotate("", xy=(x2, y), xytext=(x1, y),
                    arrowprops=dict(arrowstyle=style, color=lc, lw=1.3),
                    zorder=3)
        mx = (x1 + x2) / 2 + offset
        va = "bottom" if not ret else "top"
        dy = 0.08 if not ret else -0.06
        ax.text(mx, y + dy, label,
                ha="center", va=va, fontsize=6.8,
                color=lc if ret else color,
                style="italic" if ret else "normal",
                zorder=4)

    def activation(x, y_top, y_bot, color):
        rect = FancyBboxPatch((x - 0.08, y_bot), 0.16, y_top - y_bot,
                              boxstyle="square,pad=0.0",
                              facecolor=color, edgecolor=NAVY,
                              linewidth=0.8, alpha=0.85, zorder=3)
        ax.add_patch(rect)

    def divider(y, label):
        ax.plot([0.3, 15.7], [y, y], color=MGRAY,
                lw=0.8, linestyle=":", zorder=2)
        ax.text(0.35, y + 0.07, label, ha="left", fontsize=7.5,
                color=MGRAY, style="italic", zorder=3)

    # ── INFERENCE SEQUENCE ────────────────────────────────────────────────────
    divider(8.75, "Inference Flow — POST /api/v1/infer")

    activation(3.2, 8.7, 2.8, NAVY)

    msg(8.5,  1.2, 3.2,   "POST /infer { features }",    color=BLUE2)
    msg(8.1,  3.2, 5.2,   "predict(features)",            color=GREEN)
    msg(7.8,  5.2, 3.2,   "prediction, fraud_score",      ret=True, color=GREEN)
    msg(7.5,  3.2, 5.2,   "explain(features)",            color=GREEN)
    msg(7.2,  5.2, 3.2,   "shap_values dict",             ret=True, color=GREEN)
    msg(6.9,  3.2, 11.4,  "quarantine_host() [if≥0.9]",  color=RED)
    msg(6.6,  3.2, 5.2,   "build_audit_payload()",        color=AMBER)
    msg(6.3,  5.2, 3.2,   "payload + payload_hash",       ret=True, color=AMBER)
    msg(6.0,  3.2, 7.2,   "ipfs.store(payload)",          color=TEAL)
    msg(5.7,  7.2, 3.2,   "CID",                          ret=True, color=TEAL)
    msg(5.4,  3.2, 9.4,   "record_explanation(id,CID,hash)", color=AMBER)
    msg(5.1,  9.4, 13.4,  "recordExplanation()",          color=ORANGE)
    msg(4.8,  13.4, 9.4,  "tx_hash",                      ret=True, color=ORANGE)
    msg(4.5,  9.4, 3.2,   "tx_hash",                      ret=True, color=AMBER)
    msg(4.2,  3.2, 1.2,   "InferenceResponse {id, prediction,\nshap_values, cid, tx_hash}",
        ret=True, color=BLUE2)

    # ── VERIFICATION SEQUENCE ─────────────────────────────────────────────────
    divider(3.85, "Verification Flow — POST /api/v1/verify")

    activation(3.2, 3.8, 1.0, NAVY)

    msg(3.6,  1.2,  3.2,  "POST /verify { inference_id }",  color=BLUE2)
    msg(3.35, 3.2,  9.4,  "get_audit_record(id)",           color=AMBER)
    msg(3.1,  9.4,  13.4, "getAuditRecord(id)",             color=ORANGE)
    msg(2.85, 13.4, 9.4,  "cid, stored_hash",               ret=True, color=ORANGE)
    msg(2.6,  9.4,  3.2,  "record dict",                    ret=True, color=AMBER)
    msg(2.35, 3.2,  7.2,  "ipfs.retrieve(cid)",             color=TEAL)
    msg(2.1,  7.2,  3.2,  "payload JSON",                   ret=True, color=TEAL)
    msg(1.85, 3.2,  9.4,  "verify_integrity(id, payload)",  color=RED)
    msg(1.6,  9.4,  3.2,  "is_valid True/False",            ret=True, color=RED)
    msg(1.35, 3.2,  11.4, "block_host(ip) [if FAIL]",       color=RED)
    msg(1.1,  3.2,  1.2,  "VerifyResponse { is_valid }",    ret=True, color=BLUE2)

    plt.tight_layout()
    save(fig, "sequence_diagram.png")


# ══════════════════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print("\nGenerating all 6 diagrams...")
    print()
    gantt_chart()
    system_architecture()
    data_flow_diagram()
    use_case_diagram()
    class_diagram()
    sequence_diagram()
    print()
    print("All diagrams saved to: figures/")
    print()
    out = os.path.join(os.path.dirname(__file__), "..", "..", "figures")
    for f in sorted(os.listdir(out)):
        size = os.path.getsize(os.path.join(out, f))
        print(f"  {f:<35}  {size//1024} KB")
    print()
