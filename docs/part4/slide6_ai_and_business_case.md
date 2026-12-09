# Slide 6: AI Size Forecast & Business Case (Olim Boboev)

> **Defense timing:** ~30–40 seconds (part of the final 1-minute wrap-up with Slide 7).  
> **Key rule:** Say **"in our simulated data"** — never say "after a real pilot".

## Slide Visual Layout (for Bagdat / Presentation Deck)

**Title:** AI Size-Level Demand Forecast & Business Case (Part 4)  
**Subtitle:** Turning sold-out M/L pain points and waitlist requests into a smarter sewing plan

### Left Column — AI Proof of Concept (Decision 2)
- **Data used (simulated):** 491 produced apparel units + 54 waitlist entries across 5 finished drops (`order_items`, `products`, `inventory`, `waitlist`).
- **Why waitlist matters:** Sold-out sizes (`M` 50% stock-out) undercount true demand; `Demand = Sold + Waitlist`.
- **Method:** L2-regularized **Ridge Regression (`alpha=5.0`)** with `size + category × size` interactions (zero PII, compliant with RK Law No. 94-V).
- **Drop 5 Holdout Results (*Born To Hustle*, 105 units):**
  - Share MAE: **4.94 pp** vs. **6.60 pp** current rule (**−25% error**) vs. **9.20 pp** equal split
  - Simulated sell-through: **81.0%** (85/105) vs. **76.2%** (80/105) actual
  - Leftover stock: **20 vs. 25 units (−20%)** · Unmet waitlist: **12 vs. 17 (−29%)**
- **Human-in-the-Loop:** AI recommends units to sew per category/size; **owner approves** final PO for MOQ, cut fit, and budget.

### Right Column — Change Management & Business Case
- **Rollout & Training (Weeks 10–14, Part 2):**
  - **<30 min hands-on training (NFR-3)** + 1-page Kanban SOP; automated WhatsApp kept so managers adopt without friction.
  - **2-drop shadow pilot** comparing AI vs. manual sizing before full switch.
- **Business Case (Year 1, aligned with Part 2):**
  - **Year-1 Budget (Part 2):** **7,436,000 ₸** (5.6 M build + 960k KZ cloud/WhatsApp API + 876k training/buffer; **AI adds 0 ₸ licensing**).
  - **Illustrative Annual Value:** **~1.39 M ₸/yr** (+430k recovered sales margin, +360k reduced dead stock, +300k manager time saved, +300k CRM repeat uplift).
  - **Recommendation:** **Conditional Go (Phased)** — launch lean MVP + run AI forecast in advisory mode for 2 live drops to replace synthetic data.

*(Attach chart `ai/fig_holdout_benchmark.png` or `ai/fig_supply_vs_demand.png` on Slide 6.)*

---

## Speaker Script (~35 seconds)

> "In our simulated data, BASQA's main inventory pain point is producing sizes nearly evenly while buyers mostly want M and L—causing 50% stock-outs on M and leftovers on XS and XXL.  
> For Part 4, I built a Ridge Regression size-forecast model trained on past sales plus waitlist requests—and integrated it directly into our app's **AI forecast** page. On our holdout drop *Born To Hustle*, it cut size-share error by 25%, lifted simulated sell-through from 76% to 81%, and reduced leftovers by 20%.  
> Because the owner still approves sewing quantities for MOQs and budget, AI stays an advisor—with managers trained in under 30 minutes and a phased two-drop pilot. At BASQA's current 10.9 million tenge revenue, a full 7.4 million tenge agency build takes several years to pay back, so we recommend a lean phased launch with the AI forecast in advisory mode."
