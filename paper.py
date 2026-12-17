"""Typeset the snapshot study. Benchmark tables and charts are read from disk."""

from pathlib import Path
import pandas as pd
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph
from reportlab.lib.utils import ImageReader

root = Path("results/benchmark")
scores = pd.read_csv(root / "summary.csv").set_index("method")
pdf = Canvas("reports/InsightGuard.pdf", pagesize=(600, 820))
pdf.setTitle("InsightGuard | When better forecasts miss more incidents")
pdf.setAuthor("Hanna Zhang | AI-assisted portfolio study")
navy = "#172946"
blue = "#3753B9"
green = "#087B73"
grey = "#52657C"


def text(x, y, v, size=10, col=navy, bold=False):
    pdf.setFillColor(HexColor(col))
    pdf.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    pdf.drawString(x, y, str(v))


def page(i, k, title):
    global y
    if i > 1:
        assert y > 42, y
        pdf.showPage()
    pdf.setFillColor(HexColor(blue))
    pdf.rect(0, 812, 600, 8, fill=1, stroke=0)
    text(42, 775, "INSIGHTGUARD     /     RESEARCH NOTE", 10, blue, True)
    text(420, 775, "HANNA ZHANG     /     2026", 9, grey)
    text(42, 725, k.upper(), 10, green, True)
    text(42, 690, title, 23, navy, True)
    text(
        42,
        24,
        "Olist marketplace   /   Historical analysis and controlled replay",
        9,
        grey,
    )
    text(520, 24, f"{i:02}   /   08", 9, blue, True)
    y = 665


def h(t):
    global y
    y -= 17
    text(42, y, t, 13, blue, True)
    y -= 10


def p(v):
    global y
    block = Paragraph(
        v,
        ParagraphStyle(
            "body",
            fontName="Helvetica",
            fontSize=11,
            leading=16,
            textColor=HexColor(navy),
        ),
    )
    height = block.wrap(510, 750)[1]
    block.drawOn(pdf, 42, y - height)
    y -= height + 12


def table(rows, widths):
    global y
    for i, row in enumerate(rows):
        pdf.setFillColor(
            HexColor("#E6EDFE" if i == 0 else "#F2F6FA" if i % 2 else "#FFFFFF")
        )
        pdf.rect(42, y - 24, 516, 24, fill=1, stroke=0)
        x = 50
        for s, width in zip(row, widths):
            text(x, y - 16, s, 10, navy, i == 0)
            x += width
        y -= 24
    y -= 12


def fig(name, maxh=225):
    global y
    image = ImageReader(str(root / (name + ".png")))
    a, b = image.getSize()
    scale = min(515 / a, maxh / b)
    y -= scale * b
    pdf.drawImage(image, (600 - a * scale) / 2, y, a * scale, b * scale)
    y -= 12


page(1, "01   /   Abstract", "When better forecasts miss more incidents")
p(
    "A marketplace analyst sees a fall in daily merchandise value. Should the team inspect the data pipeline, investigate a segment or accept ordinary variation? InsightGuard connects those decisions through an order ledger, five one-step monitors and an auditable report."
)
table(
    [
        ["Evidence", "Scope", "Primary question"],
        ["Olist purchases [1]", "98,353 orders", "What actually changed?"],
        ["Historical replays", "660 interventions", "Which shocks were visible?"],
        ["Synthetic paths", "30 labeled series", "How costly were false alarms?"],
        ["Typed reports", "504 variants", "Which claims survive review?"],
    ],
    [150, 150, 210],
)
h("A forecast and an alarm serve different decisions")
p(
    "Weekday adjustment improved test weighted absolute percentage error (WAPE) from 24.72% to 21.88% against a matched baseline. Yet the seasonal detector caught just 21.2% of injected events on real order backgrounds. A rolling Z-score caught 45.8%. A volatile calibration quarter left the seasonal alarm unusually conservative."
)
h("A large contributor can gain share during a decline")
p(
    "On May 23, 2018, São Paulo accounted for R$13,758 of a R$38,783 weekly GMV decline while its order share rose. An investigation based only on absolute loss could wrongly target the region. A separate July comparison reversed the sign of average order value after conditioning on purchase history."
)
h("Decision")
p(
    "Use the seasonal center for planning and evaluate a more sensitive alert rule against analyst capacity. Require count reconciliation before escalating. Treat subgroup rankings as leads. No interventions were run on customers and no realized savings are claimed."
)
h("Study boundaries")
p(
    "This is an AI-assisted portfolio analysis of a fixed, anonymized extract. Historical incident labels, campaign exposures, visits and reliable refund outcomes are unavailable. The reporting study tests structured mutations only."
)
page(2, "02   /   Data engineering", "From item prices to a monitored ledger")
p(
    "Olist provides multiple relational grains, sufficiently dense weekday cycles and a cross-order customer identifier [1]. These fields permit a direct test of join inflation and customer mix. Neither sessions nor impressions can be inferred from purchases."
)
h("Population and scope")
table(
    [
        ["Step", "Count", "Interpretation"],
        ["Raw purchases", "99,441", "All statuses in the snapshot"],
        ["Item lines", "112,650", "Product units before aggregation"],
        ["Priced baskets", "98,666", "775 purchases lack item lines"],
        ["Study purchases", "98,353", "Jan 2017 through Aug 2018"],
        ["Distinct buyers", "95,121", "Across the full study period"],
    ],
    [165, 108, 235],
)
p(
    "Gross merchandise value (GMV) sums item prices at purchase time, including later cancellations. Freight, split tender amounts and final fulfillment states are outside the identity. The result is gross demand recorded in the extract. Settled sales would require a different population."
)
h("A falsifiable join check")
p(
    "Restrict to orders represented in both items and payments. Joining raw rows lifts R$13,591,508.73 to R$14,209,115.34 because each payment repeats every item. Independent aggregation restores one basket per order. Integer-cent reconciliation gives zero discrepancy in the full and study checks."
)
h("Monitoring eligibility")
p(
    "Monday averages 186 orders against 125 on Saturday outside critical dates. The calendar retains six empty dates as gaps. Warnings flag unusual volume, a jump in unknown categories or disappearance of a frequent category. August 29 onward is withheld from evaluation. A July cutoff checks sensitivity to earlier deterioration."
)
p(
    "Order history starts in 2016. The first observed order is labeled new, subsequent orders returning. This is an order status within a truncated history. The largest merchandise subtotal assigns one category per basket, understating exposure to secondary categories."
)
page(3, "03   /   Statistical design", "Which observations can a detector see?")
p(
    "Following rolling-origin evaluation [2], each forecast sees only earlier dates. January through September 2017 initializes history. October through December calibrates the 95th percentile of absolute scores using the higher order statistic. January 1 through August 28, 2018 supplies 240 test days. Centers adapt daily, while cutoffs remain fixed."
)
h("Comparable alarm rules")
table(
    [
        ["Model", "Center", "Score before absolute value"],
        ["Fixed", "28-day mean", "Relative error"],
        ["Z-score", "28-day mean", "Error / trailing sample SD"],
        ["MAD", "28-day median", "Error / (1.4826 x MAD)"],
        ["Seasonal", "Median x weekday lift", "Error / robust residual scale"],
        ["EWMA", "28-day mean", "0.35 x Z + 0.65 x previous state"],
    ],
    [100, 165, 245],
)
p(
    "For Seasonal, divide each earlier same-weekday value by its own preceding 28-day median. Take the median of up to eight ratios, requiring four. Scale current error by 1.4826 times the median absolute error of the previous 42 days. Report center plus or minus cutoff times scale, clipping the lower bound at zero. EWMA uses separate Z bands for single-day readings [3]."
)
h("Separate three kinds of evidence")
p(
    "Unaltered history supports forecast errors and alert counts. For stress testing, copy order records at ten origins 22 days apart. Cross eleven faults or demand changes with two durations and three magnitudes. Add ten untouched controls. Match the first alarm within each intervention. Delay is conditional on a hit. Repeated alarms count once per event."
)
p(
    "Only the 30 synthetic paths have known negative days. Their weekday means come from training, with independent lognormal noise of log SD 0.15 and six scheduled test changes each. Compute daily micro F1 without relabeling neighboring points [4]. This simplifying noise model favors stable weekly patterns."
)
p(
    "Resample the ten origin clusters 2,000 times for percentile intervals. Reused history, few clusters and seed-specific realizations restrict inference to sensitivity under this design."
)
page(4, "04   /   Results", "The preferred rule depends on the loss")
rows = [["Method", "F1", "False / 30", "WAPE", "Coverage", "Event hit", "Delay (d)"]]
for m, r in scores.iterrows():
    rows.append(
        [
            m,
            f"{r.f1:.3f}",
            f"{r.alerts_30d:.2f}",
            f"{r.wape:.1%}",
            f"{r.coverage:.1%}",
            f"{r.event_recall:.1%}",
            f"{r.delay:.2f}",
        ]
    )
table(rows, [90, 50, 80, 66, 82, 80, 64])
p(
    "F1 and false alarms per 30 negative days use synthetic labels. WAPE and coverage use original history. Event hits and mean delay use injected historical windows. Delay excludes misses, so a short delay can accompany poor recall."
)
fig("event_recall", 185)
h("RQ1   /   Fewer false alarms than a percentage rule?")
p(
    "Yes on the labeled generator. Seasonal issued 1.01 false alerts per 30 negative days versus 2.33 for Fixed. Z-score issued 0.86. Removing weekday lift alone reduced F1 from 0.600 to 0.569. Replacing robust residual scale with RMS reduced it to 0.559. This does not establish a real-world false-positive rate."
)
p(
    "Z-score event recall was 45.8% (origin interval 38.8–53.9%), compared with 21.2% (11.4–31.7%) for Seasonal. Counting only windows without a pre-existing alert gives incremental hits on 36.4% and 16.8% of all trials respectively."
)
page(5, "05   /   Error analysis", "The lower bound reached zero")
fig("failure_trace", 228)
p(
    "Seed 2321 removes orders at an 80% target rate for 14 days from July 25, 2018. Relative to the same unmodified records, merchandise value fell by R$438,690.33. All five monitors missed this intervention. The amount is a simulated gap."
)
h("Why was the change invisible?")
p(
    "The largest five validation seasonal scores cluster during November 20–26, 2017. The frozen threshold of 3.813 exceeds the maximum replay score of 2.963. The seasonal lower band was zero throughout the intervention. No nonnegative observation could cross it downward. Adaptation also moves the center toward a persistent change."
)
h("A sensitivity check")
p(
    "Z-score recall rose from 25.9% at 20% intervention magnitude to 63.2% at 80%. Category shocks were particularly difficult, at 11.7% overall. Even an extreme local decline can have little effect on total platform value. Excluding August improves seasonal WAPE to 19.42%, while coverage stays above 99%."
)
h("Operational implication")
p(
    "Review negative-tail sensitivity separately from positive spikes. Pre-register log-scale or asymmetric bands and an escalation budget on another period. Retain an upstream count check. Do not retune the published test results after seeing this failure."
)
page(6, "06   /   Attribution", "Two historical investigations")
h("RQ2   /   Can a segment be located?")
p(
    "Within a supplied dimension, rank eligible segments by absolute BRL loss in the decline direction [5]. Require five reference orders. Among 60 state and 60 category shocks the correct label ranks first in 73.3% and 58.3% respectively. Top-three rates reach 90.0% and 76.7%. The corresponding mean absolute errors in estimated loss are R$5,608 and R$2,358. Historical drift survives the comparison."
)
h("The algebra of a basket")
p(
    "Let G = B x F x A, where B counts buyers, F is orders per buyer and A is GMV per order. Average the marginal change from replacing a factor in all six possible sequences [6]. Each sequence telescopes to the same total. For positive endpoints a second allocation multiplies each log ratio by (G1 - G0) / log(G1 / G0), using G0 at equality."
)
table(
    [
        ["Historical pair", "Buyers", "Frequency", "AOV", "Total (R$)"],
        ["Nov 24 vs 17, 2017", "+139,223", "+219", "-15,997", "+123,445"],
        ["May 23 vs 16, 2018", "-32,554", "-101", "-6,128", "-38,783"],
    ],
    [155, 88, 95, 85, 85],
)
h("Case A   /   Check the spike first")
p(
    "On November 24 the seasonal forecast was R$24,386 against R$152,654 observed. The historical comparison uses R$29,209 as its base. Buyers rose from 187 to 1,151, offset by smaller baskets. Validate duplicate submissions and campaign logs before planning inventory. The log allocation assigns R$135,656 to buyers because it shares interactions differently."
)
h("Case B   /   A loss need not signal regional weakness")
p(
    "On May 23 the seasonal forecast was R$43,212 against R$17,501 observed. São Paulo lost R$13,758 versus May 16 while order share rose from 49.0% to 59.8%. A two-sided Fisher test of share has BH-adjusted q = 0.907 [7]. Inspect platform availability and acquisition records before changing regional spend. Repeated buyers and selection weaken inference."
)
page(7, "07   /   Composition and release controls", "A reversal inside a small change")
h("Case C   /   July 13–19 vs July 6–12, 2018")
table(
    [
        ["Order history", "Prior orders", "Later orders", "Prior AOV", "Later AOV"],
        ["New", "834", "1,425", "149.74", "149.94"],
        ["Returning", "28", "66", "118.28", "119.78"],
        ["Combined", "862", "1,491", "148.72", "148.60"],
    ],
    [130, 100, 100, 90, 90],
)
p(
    "Both groups improved, yet overall AOV fell by R$0.113. Returning baskets, smaller on average, gained weight from 3.25% to 4.43%. Using unrounded values, the within-group effect was +0.250 and the mix effect was -0.363. Avoid interpreting this as basket erosion."
)
h("RQ3   /   How common was the reversal?")
p(
    "Write AOV as the sum of order shares w times group means m. For each group, the change in wm equals average w times change in m plus average m times change in w. For entrants or exits carry the observed mean to the empty side and assign the movement to mix. Exclude those pairs from strict reversal tests [8]."
)
p(
    "One reversal appeared among 570 eligible sliding pairs from 589 scans. Require both labels and at least five observations each per period, excluding critical dates. Windows overlap and the case was selected retrospectively. Check identity continuity and confidence intervals on fresh data before taking action."
)
h("RQ4   /   Can a verifier prevent unsupported reports?")
p(
    "Inspired by atomic factual checks [9], compare typed claims to independently retained evidence. At each of 84 Sunday endpoints keep a valid report and mutate amount, direction, percent unit, causal language or evidence ID separately. Accepting all would release 420 flawed reports. Exact matching rejects all 420 and retains all 84 controls. Coverage is 16.7% at zero observed report error on this artificial mixture."
)
p(
    "This is a contract test. It cannot estimate free-text hallucination rates, verify an erroneous warehouse or establish an advantage over real LLM output."
)
page(8, "08   /   Decisions and references", "What would justify an intervention?")
h("Proposed experiment   /   Checkout reliability")
p(
    "If availability logs independently implicate checkout, test a retry-safe checkout path against the existing flow. Assign eligible signed-in buyers persistently 1:1 before exposure. Count at most one completed order per buyer within 24 hours for the binary primary outcome. Track duplicate payments, latency and cancellation as guardrails."
)
p(
    "Planning assumptions only. For a 20% baseline, one percentage point minimum detectable effect, two-sided 5% size and 80% power, the local normal approximation gives 2 x 0.2 x 0.8 x (1.96 + 0.84)² / 0.01² = 25,088 buyers per arm. Use a fixed horizon, intention-to-treat difference in proportions and a 95% interval. Require a positive lower bound and pre-agreed guardrail margins. No such trial was conducted."
)
h("Next evidence")
p(
    "Collect adjudicated incidents, exposure logs and independent ingestion counts. Reserve a later season for asymmetric calibration and ask blinded reviewers to score paired human and model reports. Extend beyond this single marketplace before transferring thresholds."
)
h("References   /   Select a title to open the source")
refs = [
    (
        "Olist. Brazilian E-Commerce Public Dataset. CC BY-NC-SA 4.0.",
        "https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce",
    ),
    (
        "Hyndman & Athanasopoulos. Forecasting: Principles and Practice, §5.10.",
        "https://otexts.com/fpp3/tscv.html",
    ),
    (
        "NIST. Dataplot Reference Manual. EWMA Control Chart.",
        "https://itl.nist.gov/div898/software/dataplot/refman1/auxillar/ewma.htm",
    ),
    (
        "Kim et al. Towards a Rigorous Evaluation of Time-series Anomaly Detection.",
        "https://arxiv.org/abs/2109.05257",
    ),
    (
        "HotSpot. Anomaly Localization for Additive KPIs With Multi-Dimensional Attributes.",
        "https://ieeexplore.ieee.org/document/8288614/",
    ),
    (
        "Shorrocks. Decomposition procedures for distributional analysis. 2013.",
        "https://doi.org/10.1007/s10888-011-9214-z",
    ),
    (
        "Benjamini & Hochberg. Controlling the False Discovery Rate. 1995.",
        "https://doi.org/10.1111/j.2517-6161.1995.tb02031.x",
    ),
    (
        "Simpson. The Interpretation of Interaction in Contingency Tables. 1951.",
        "https://academic.oup.com/jrsssb/article/13/2/238/7026675",
    ),
    (
        "Min et al. FActScore. EMNLP 2023.",
        "https://aclanthology.org/2023.emnlp-main.741/",
    ),
]
for i, (label, url) in enumerate(refs, 1):
    y -= 21
    text(42, y, f"[{i}]   " + label, 10, blue)
    pdf.linkURL(url, (42, y - 2, 555, y + 12))
assert y > 42, y
pdf.save()
