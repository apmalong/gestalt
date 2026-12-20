# Layout and positioning: research notes

Purpose: back measurable layout defaults and checks for gestalt, the way `check()` backs palettes with contrast and color-blind separation. These notes feed the next milestones: direct labels, small multiples, and minimal forms (slopegraphs, dot plots, range-frame axes).

Each finding is tagged:

- **measured**: comes from an experiment or a formal method.
- **recommendation**: a practitioner's guidance, with no experiment behind it.
- **secondhand**: I could not reach the primary text and am quoting someone who cites it.

Page numbers for Tufte were read from scanned copies of the books (see Sources). Where a scan's running heads left a page in doubt, I give a range. Researched 2026-12-17.

## Summary

| Principle | Rule | Kind | Source |
|---|---|---|---|
| Proximity strength | Grouping strength falls off exponentially with *relative* distance. Only the ratio of the competing distances matters, not the absolute size. | measured | Kubovy, Holcombe & Wagemans 1998 |
| Proximity threshold | If one spacing is more than about 1.5 times the other, people almost never see grouping along the longer spacing. | measured (secondhand) | Kubovy et al., cited in Wagemans et al. 2012 §3.3.3 |
| Proximity + similarity | The two effects add up (they are additive in log-odds). | measured (secondhand) | Kubovy & van den Berg 2008, cited in Wagemans et al. 2012 §3.3.3 |
| Common region | Elements inside the same bounded region group together, and this beats proximity and similarity. | measured (demonstrations) | Palmer 1992 |
| Uniform connectedness | Connected regions of uniform color are seen as single units before grouping happens, even against proximity and similarity. | measured (demonstrations) | Palmer & Rock 1994 |
| Connectedness | Connectedness beats proximity, size, color and shape. | recommendation (secondhand) | Ware 2004, cited in Heer's UW CSE442 slides |
| Containers | Common region (boxes) was the strongest cue for complex structure. Alignment was the weakest. Several cues that agree work best. | measured | Bae & Watson 2014 |
| Small multiples | Use the same design and the same scales in every panel. | recommendation | Tufte EI 1990 p. 67; VDQI p. 175; Wilke ch. 21.1 |
| Panel alignment | Align the axes of all panels. | recommendation | Wilke ch. 21.2 |
| Separate vs. shared space | Separate charts are faster for comparisons across a large visual span. One shared chart is faster over a small span. | measured | Javed, McDonnel & Elmqvist 2010 |
| Minimum panel height | For line charts, 24 px (6.8 mm) was as accurate as 48 px and faster. Error rises steadily below 24 px. | measured | Heer, Kong & Agrawala 2009 |
| Superimposed layers | Two layers are achievable, three with careful design. | recommendation | Munzner VAD 2014 ch. 12 (slides) |
| Banking to 45° | Choose the aspect ratio that centers line-segment orientations on 45°. | measured (2-segment experiment), later disputed | Cleveland, McGill & McGill 1988 (secondhand) |
| 45° is not optimal | In general, slope-ratio error is not smallest at 45°. With the angle strategy, the best mid-angle moves below 30°. | measured | Talbot, Gerth & Hanrahan 2012 |
| Arc-length banking | Minimize the curve's total length while holding the plot area constant. Recommended as the default method. | formal method | Talbot, Gerth & Hanrahan 2011 |
| Multi-scale banking | Bank each frequency scale separately, giving one aspect ratio per trend. | formal method | Heer & Agrawala 2006 |
| Default aspect ratio | If the data does not suggest a shape, make the chart about 50% wider than tall. | recommendation | Tufte VDQI p. 190 |
| Range-frame | The axis line spans only the data's minimum to maximum. | recommendation | Tufte VDQI pp. 130–132 |
| Layering | Mute grids and context relative to the data. Clutter grows with figure–ground contrast. | recommendation | Tufte EI pp. 53, 59–62 |
| Direct labels | Remove the legend where possible and put labels on the data, for example at line ends. | recommendation | Wilke ch. 20 |
| Direct labels speed | Direct labels were read faster than a separate key. | measured (secondhand) | Milroy & Poulton 1978 |
| Legend order | Order the legend to match the visual order of the data. Matching cut comprehension time and eye movements between data and legend. | measured + recommendation | Huestegge & Philipp 2011; Wilke ch. 20.1 |
| Color count | Colors work best for 3–5 categories. Above about 8, use direct labels instead. | recommendation | Wilke ch. 19.1 |
| Label overlap | Labels must not overlap other labels or marks. Point labels have a ranked set of preferred positions. | formal method | Christensen, Marks & Shieber 1995; Imhof 1975 |
| Point label position | Upper right is preferred. | recommendation | Imhof 1975 (secondhand via Ormeling; Kern & Brewer) |
| Dashboard placement | Put the most important data in the most prominent position (top left). Put related data next to each other. | recommendation | Few 2006 (Pitfall #9) |

---

## 1. Gestalt grouping applied to charts

### Proximity has a law, and the law is a ratio (measured)

- Kubovy, Holcombe & Wagemans (1998), "On the lawfulness of grouping by proximity", *Cognitive Psychology* 35(1):71–98, doi:10.1006/cogp.1997.0673. Abstract (PubMed 9520318): "relative strength of grouping into strips of dots of a particular orientation approximates a decreasing exponential function of the relative distance between dots in that orientation." Configural properties such as angles and symmetry "do not matter". The rule holds when space and time are rescaled, and also for units that are themselves groups (pairs of dots).
- Wagemans et al. (2012), "A Century of Gestalt Psychology in Visual Perception I", *Psychological Bulletin* 138(6):1172–1217, §3.3.3 "The pure-distance law and the additivity of grouping principles" ([PMC3482144](https://pmc.ncbi.nlm.nih.gov/articles/PMC3482144)). The review says that "If the ratio of the longer to the shorter vector is larger than about 1.5", grouping along the longer orientation almost never occurs. It describes the log-odds attraction function as linear in relative distance, with a slope that varies by person. I did not find the exact equation in the review, and I did not read the 1998 paper's body.
- The same section reports Oyama (1961): t_h / t_v = (d_h / d_v)^−α, with α ≈ 2.89. Here t is the time spent seeing each organization and d is the spacing. **Secondhand.**
- Kubovy & van den Berg (2008), *Psychological Review*: proximity and similarity combine additively. Their indifference curves are "parallel in log-odds space". **Secondhand** via Wagemans et al. §3.3.3.

What this means for gestalt: proximity is scale-free, so a check can compare ratios of pixel distances in the rendered SVG without converting to physical units. A ratio of 1.5 is the experimental point where grouping becomes near-certain in dot lattices. Applying it to labels and panel gutters is an extrapolation, not something the experiment tested.

### Common region and connectedness (measured demonstrations)

- Palmer (1992), "Common region: A new principle of perceptual grouping", *Cognitive Psychology* 24(3):436–447, doi:10.1016/0010-0285(92)90014-s. Abstract (PubMed 1516361): common region "strongly influences perceived grouping and is capable of overcoming the effects of other powerful grouping factors such as proximity and similarity". It "is dominated by the smallest background area" and "can follow a hierarchical embedding scheme". I read the abstract only, not the paper body. The abstract gives no numeric thresholds.
- Palmer & Rock (1994), "Rethinking perceptual organization: The role of uniform connectedness", *Psychonomic Bulletin & Review* 1(1):29–55, doi:10.3758/BF03200760. Abstract (PubMed 24203413): "closed regions of homogeneous properties ... tend to be perceived initially as single units", and this holds "even when opposed by powerful grouping principles such as proximity and similarity". Classical grouping then operates on top of those units. Element connectedness ("elements that share a common border tend to be grouped together") is attributed to this paper by Palmer himself in Palmer (2002), "Perceptual grouping: It's later than you think", *Current Directions in Psychological Science* 11(3):101–106 ([palmerlab PDF](https://palmerlab.berkeley.edu/pdf/Palmer.pdf)). Wagemans et al. 2012 §3.2.4 calls connectedness "the limiting case" of proximity.
- Han & Humphreys (2003), *Science in China C* 46(2):113–126 (PubMed 18758702): uniform connectedness and proximity are equally fast with one or two objects. Uniform connectedness wins as the number of objects grows. **measured.**
- Palmer (2002) also lists synchrony (Palmer & Levitin 2002): elements that change at the same time group together. This is relevant only to animation.

### Ware (secondhand only)

Ware, *Information Visualization: Perception for Design*, ch. 6 "Static and Moving Patterns" (3rd and 4th editions) covers the Gestalt laws: proximity, similarity, connectedness, continuity, symmetry, closure, figure/ground, and common fate. I could not reach the book text, so no guideline wording or page numbers are quoted here. The ranking "Connectedness overrules proximity, size, color shape [from Ware '04]" comes from Heer's UW CSE442 Perception slides (2025), which reproduce Ware's figures. The same slides also show "Rows dominate due to similarity" and "Connections are clearer with smooth contours" (continuity). Treat these as **recommendation, secondhand**.

### Competing cues in realistic layouts (measured)

Bae & Watson (2014), "Reinforcing Visual Grouping Cues to Communicate Complex Informational Structure", *IEEE TVCG* 20(12):1973–1982. They used card sorting and tree edit distance, and tested proximity, color similarity, common region, connectedness and alignment. Findings (abstract and §§ results):

1. Complex structure is best communicated with several reinforcing cues.
2. Common region "resulted in the most accurate, fastest, and most preferred structural communication" and "can compensate for the lack of other reinforcing grouping cues".
3. Alignment was "the worst communicator of both inner and outer grouping". Used alone, it harmed understanding.
4. Proximity had the second-strongest effect. Lower visual density improved clarity whenever common region was absent.

**Implication:** alignment alone will not make panels read as a group. Pair alignment with proximity, meaning a gutter between panels that is clearly larger than the spacing inside a panel, or with a shared background region.

### How the cues rank (synthesis)

From the sources above: uniform connectedness and common region win over proximity and similarity (Palmer 1992; Palmer & Rock 1994). Connectedness beats proximity and similarity (Ware via Heer; Palmer & Rock). Proximity tends to beat similarity, but the two add, so either can win depending on how strong each one is (Kubovy & van den Berg 2008). Alignment is weak on its own (Bae & Watson 2014). None of these sources gives a single universal ranking with numbers.

---

## 2. Tufte

All pages are from scans of *The Visual Display of Quantitative Information* (VDQI, 2nd ed., 2001) and *Envisioning Information* (EI, 1990). Everything in this section is a **recommendation**.

- **Data-ink ratio** (VDQI p. 93): data-ink / total ink used to print the graphic, which equals "1.0 − proportion of a graphic that can be erased". The five principles (VDQI p. 105) are: above all else show the data; maximize the data-ink ratio; erase non-data-ink; erase redundant data-ink; revise and edit. An earlier statement (p. 96) adds "within reason".
- **Range-frame** (VDQI pp. 130–132): "The frame lines should extend only to the measured limits of the data rather than ... to some arbitrary point like the next round number". The range-frame "explicitly shows the maximum and minimum of both variables". A "small shift" turns it into a quartile plot (p. 132). It also works along a single axis (p. 132). Index entries: pp. 130, 136, 139, 149, 152.
- **Small multiples** (VDQI ch. 8 "Data Density and Small Multiples", section from p. 170; conclusion p. 175). Well-designed small multiples are "inevitably comparative, deftly multivariate, shrunken, high-density graphics, usually based on a large data matrix, drawn almost entirely with data-ink, efficient in interpretation, often narrative in content".
- **Same design in every panel** (EI p. 67, opening "Small Multiples"): "Information slices are positioned within the eyespan, so that viewers make comparisons at a glance ... Constancy of design puts the emphasis on changes in data, not changes in data frames." EI pp. 29–30 adds: "once viewers decode and comprehend the design for one slice of data, they have familiar access to data in all the other slices". VDQI p. 39 says the same: "the constancy of the design allows the viewer to focus on changes". Tufte states shared scales as "same design structure repeated"; he gives no separate numeric rule.
- **Layering and separation** (EI ch. 3 from p. 53): "Among the most powerful devices for reducing noise and enriching the content of displays is the technique of layering and separation, visually stratifying various aspects of the data" (EI pp. 51–53, at the chapter boundary).
- **1 + 1 = 3** (EI pp. 51–52 and 61–62): "when we draw two black lines, a third visual activity results, a bright white path between". Also: "The noise of 1 + 1 = 3 is directly proportional to the contrast in value (light/dark) between figure and ground. On white backgrounds, therefore, a varying range of lighter colors will minimize incidental clutter."
- **Grids** (EI pp. 59–60): "Gray grids almost always work well ... Dark grid lines are chartjunk ... even then the grid should be muted relative to the data."
- **Micro/macro readings** (EI ch. 2, pp. 37–51): detail and overview in the same display. There is no numeric rule.
- **Aspect ratio** (VDQI pp. 186–190). Graphics should "tend toward the horizontal". Tukey is quoted (p. 188): "smoothly-changing curves can stand being taller than wide, but a wiggly curve needs to be wider than tall". Playfair's ratios were mostly 1.4–1.8 (p. 189). Conclusions (p. 190): "If the nature of the data suggests the shape of the graphic, follow that suggestion. Otherwise, move toward horizontal graphics about 50 percent wider than tall."
- "Smallest effective difference" is in *Visual Explanations* (1997), which I did not check. No page given.

---

## 3. Banking to 45° and its refinements

Notation: aspect ratio α = width/height. This follows Heer & Agrawala; Cleveland and Talbot use height/width. Segment i has data slope s_i, data extents Δx_i and Δy_i, and length l_i(α). R_x and R_y are the data ranges.

- **Cleveland, McGill & McGill (1988)**, "The shape parameter of a two-variable graph", *JASA* 83(402):289–300, doi:10.1080/01621459.1988.10478598. **measured** (secondhand: I could not reach the paper). As described by Talbot et al. 2011 §2 and 2012 §2.1: 16 subjects judged the slope ratios of 44 line pairs. Error was smallest when the pair's mid-angle was 45°. The fitted model was |p̂ − p| = 4.39 − 0.47(p − 100) − 1.14 r + ε, where r is the angle between the lines (Talbot 2012 eq. 1). The recommended method is **median absolute slope (MS)**: pick α so that median|s_i/α| = 1. In closed form, α = M·R_x/R_y with M = median|s_i| (Heer & Agrawala 2006 §2.2).
- **Cleveland (1993)**, *Visualizing Data* and "A model for studying display methods", *JCGS* 2(4):323–343: **length-weighted average orientation (AWO)**, Σ|θ_i(α)|·l_i(α) / Σ l_i(α) = 45°, with θ_i(α) = arctan(s_i/α) (Heer & Agrawala 2006 eq. 2). Cleveland calls the resulting flatter charts more visually pleasing (per Talbot 2011 §2). I did not access *Visualizing Data*, so no chapter or page is given. **secondhand.**
- **Heer & Agrawala (2006)**, "Multi-Scale Banking to 45 Degrees", *IEEE TVCG* 12(5):701–708 ([author PDF](https://homes.cs.washington.edu/~jheer/files/2006-Banking-InfoVis.pdf)). **formal method.**
  - Average absolute orientation (AO): mean |θ_i(α)| = 45° (eq. 1).
  - Global orientation resolution (GOR): maximize Σ_{i,j} r_ij(α)², where r_ij is the acute angle between segments i and j (eq. 3). Local orientation resolution (LOR) uses only successive pairs. Both need flat and vertical segments culled first.
  - Results across four datasets (Table 1): AO ≈ GOR, and AS (average slope = 1) ≈ AWO. MS falls between them. "What remains unclear is which banking approach is the most perceptually effective."
  - Multi-scale banking (§3): FFT, then power spectrum, then smoothing with a Gaussian (window 3, σ 1). Threshold at the mean power, keep the highest frequency of each contiguous clump, then low-pass filter at each scale and bank the trend. The output is one aspect ratio per scale of interest. This suits a "show the trend and the seasonality" pair of panels.
- **Talbot, Gerth & Hanrahan (2011)**, "Arc Length-Based Aspect Ratio Selection", *IEEE TVCG* 17(12):2276–2282, doi:10.1109/TVCG.2011.167 ([Tableau PDF](https://tableau.com/sites/default/files/2023-01/infovis2011-talbot-arclengthbanking.pdf)). **formal method.**
  - Rule (§3.2, eq. 1): min over a > 0 of Σ_i ‖(Δx_i / a, a·Δy_i)‖. This is a squeeze mapping that preserves area. There is no closed form, but there is a unique minimum. Optimize over log a.
  - Manhattan variant (§3.4, eq. 3), closed form: a² = Σ|Δx_i| / Σ|Δy_i|. This equals Guha & Cleveland's resultant-vector method, and equals AS for equally spaced series.
  - Claimed properties: invariant to scale and parameterization, robust, symmetry-preserving, O(n). A straight line banks to 45°, and an ellipse banks to a circle. "We believe arc length should become the default aspect ratio selection method." On time series it gives a compromise between the earlier methods.
  - Caveat (§5): "we have not presented any perceptual reasons to prefer our aspect ratio selection method over others."
- **Talbot, Gerth & Hanrahan (2012)**, "An Empirical Model of Slope Ratio Comparisons", *IEEE TVCG* 18(12) (InfoVis 2012, corrected Feb 2013; [Tableau PDF](https://tableau.com/sites/default/files/2023-01/infovis2012-talbot-modelratiocomparisons.pdf)). **measured.**
  - "slope ratio errors are not minimized around 45°" (abstract). When people judge by angle, the best mid-angle shifts "from near 45° to below 30°" as the true ratio falls. There are large errors for tall-narrow aspect ratios and small errors for short-wide ones.
  - A visible baseline "nearly eliminates the judgment error for mid-angles less than 45°" (§7).
  - Conclusion: "the theory of aspect ratio selection is not as simple as it once seemed."

**Takeaway for gestalt:** 45° is a defensible default, not a perceptual optimum. Erring wide is safer than erring tall (Talbot 2012; Tufte p. 190). Arc-length banking is cheap and robust enough to compute a suggested aspect ratio from the data.

---

## 4. Munzner, *Visualization Analysis & Design* (2014), ch. 12 "Facet into Multiple Views"

I could not access the book chapter. Everything below comes from Munzner's own ch. 12 lecture slides, CPSC 547, 14 Feb 2017 ([facet-ballotmaps.pdf](https://www.cs.ubc.ca/~tmm/courses/547-17/slides/facet-ballotmaps.pdf)). No book page numbers. **recommendation.**

- **Three choices:** juxtapose (side-by-side views), partition (split the data across views), superimpose (layers in one view).
- **Juxtapose: coordinate by** shared encoding (same or different), shared data (all, subset or none), shared navigation, and linked highlighting. The design-choice matrix:
  - same encoding + all data = redundant
  - same encoding + subset = overview/detail
  - same encoding + no shared data = **small multiples**
  - different encoding + all data = multiform
  - different encoding + no shared data = no linkage
- **Why juxtapose:** "lower cognitive load to move eyes between 2 views than remembering previous state with 1". The cost is display area: "2 views side by side each have only half the area of 1 view". How many views is too many is listed as an "open research question".
- **Partition:** it "encodes association between items using spatial proximity", and "order in which attribs used to split" has "major implications for what patterns are visible". Example: grouped bars split by state make comparisons within a state easy and across ages hard. Small multiples split by age reverse that.
- **Superimpose:** keep layers distinguishable with "different, nonoverlapping channels". "Two layers achieveable, three with careful design." Lines: "up to a few dozen, but not hundreds". "Get it right in black and white", meaning check luminance contrast between layers (Stone 2010).
- **Evidence Munzner cites:** Javed, McDonnel & Elmqvist (2010), "Graphical Perception of Multiple Time Series", *IEEE TVCG* 16(6):927–934 (PubMed 20975129). **measured:** separate-chart techniques such as small multiples "are generally more efficient for comparisons across time series with a large visual span". Shared-space line graphs "are typically more efficient for comparisons over smaller visual spans".

**When to use which:** superimpose for local comparisons between a few series. Juxtapose as small multiples for many series or global comparisons (trend, slope). Choose the partition order by which comparison should be easy.

---

## 5. Few, *Information Dashboard Design* (2006)

I could not access the book. The only primary text reached was Few's white paper "Common Pitfalls in Dashboard Design" (Perceptual Edge, Feb 2006), which "is based on a chapter in" the book (ch. 3, "Thirteen Common Mistakes"). **recommendation.**

- **Pitfall #9, "Arranging the data poorly":** use "appropriate placement of information based on importance and desired viewing sequence, along with visual design that segregates data into meaningful groups without fragmenting it into a confusing labyrinth". "The most prominent position" is "the top left". A trend line that "logically relates to" a meter should sit "next to the meter so their relationship can be easily seen". "Data that should be compared ought to be arranged and visually designed to encourage comparisons."
- **Pitfall #10:** "When everything is visually prominent, nothing stands out." Non-data elements made prominent "by ... position on the screen and the use of strong borders" "should therefore be subdued".
- **Not verified:** the book's ch. 4 list of Gestalt principles (proximity, similarity, enclosure, closure, continuity, connection) and its specific advice on white space versus borders. I know these from memory of the book, and I did not see the text, so treat them as unconfirmed. I found no numeric spacing rule from Few.

---

## 6. Wilke, *Fundamentals of Data Visualization* (2019; [clauswilke.com/dataviz](https://clauswilke.com/dataviz/))

Everything in this section is a **recommendation**.

- **Ch. 20 "Redundant coding"**
  - §20.1: "If there is a clear visual ordering in your data, make sure to match it in the legend." Autogenerated legends are alphabetical, and "The plotting software has no concept of the visual order the viewer will perceive."
  - §20.2 "Designing figures without legends": legends "always put an extra mental burden on the reader". Use direct labels: "place appropriate text labels or other visual elements that serve as guideposts", at line ends, on ellipses around scatter groups, or on density curves. "Whenever possible, design your figures so they don't need a legend."
  - For scatter plots, "direct label the groups rather than the individual points".
  - On colored labels: use a darker shade of the same hue for text and lines, and a lighter shade for fills.
  - When the same variable is on an axis and in color, integrate the color bar into that axis (Fig. 20.12).
  - Wilke gives no rule for legend placement (top, right or inside).
- **Ch. 21 "Multi-panel figures"**
  - §21.1 Small multiples: "it is important that each panel uses the same axis ranges and scalings". "I generally recommend against using different axis scalings". If scales must differ, say so in the caption. "Always arrange the panels ... in a meaningful and logical order." Small multiples are identified by facet labels rather than letters.
  - §21.2 Compound figures: panel letters should be consistent and "should not be the first thing you see". Use "a consistent visual language", so that one legend can serve several panels. "The axes and other graphical elements of the individual panels should all be aligned to each other. Misalignments are ugly." Wilke gives no numeric gutter size.
- **Ch. 23 "Balance the data and the context"**
  - On Tufte's ratio, the qualifier "within reason" is "critical and frequently forgotten". Too little non-data ink makes elements "appear to float in space".
  - Grid lines should run perpendicular to the key variable. At minimum, use one horizontal reference line. With a full grid, axis lines are not needed.
  - "I prefer minimal, light grids on a white background."
- **Ch. 19 "Common pitfalls of color"**, §19.1: qualitative scales "work best when there are three to five different categories". At "eight to ten ... or more" matching colors becomes too hard. "Use direct labeling instead of colors when you need to distinguish between more than about eight categorical items." It "is sufficient to label a representative subset". §19.3: "you should probably not color-code more than eight different items".
- **Ch. 24 "Don't go overboard with ... small axis labels"**: the labels are "Chances are they are too small". Check figures at print size (3–5 inches wide on screen). The chapter gives no point sizes.

---

## 7. Direct labels versus legends, and label placement

### User studies

- **Milroy & Poulton (1978)**, "Labelling graphs for improved reading speed", *Ergonomics* 21(1):55–61, doi:10.1080/00140137808931693. Reported as finding that line graphs with direct labels were read faster than graphs with a separate key. **measured, secondhand:** I could not reach the abstract or text (the publisher blocks access and Crossref and Semantic Scholar have no abstract). No effect sizes are available.
- **Huestegge & Philipp (2011)**, "Effects of spatial compatibility on integration processes in graph comprehension", *Attention, Perception & Psychophysics* 73(6):1903–1915 (PubMed 21678020). **measured** with eye tracking, over bar and line graphs in 4 experiments: "data-legend compatibility reduced the time needed to understand graphs, as well as the time needed to retrieve relevant graph information from memory", with fewer "gaze transitions between the data region and the legend". This is the experimental backing for Wilke's legend-order rule.
- I found no line-chart study that measures the best distance from a label to the end of its line.

### Cartographic label placement

- **Imhof (1975)**, "Positioning names on maps", *The American Cartographer* 2(2):128–144 (translation of a 1962 German paper). **secondhand:** I could not reach it. Its principles, as summarized by those who cite it, are: legibility, clear association between a name and its feature, and no overlap with other names or features. Kern & Brewer (*Cartographic Perspectives* 60) cite Imhof p. 131: "Where space allows, it is best to have the name beginning to the right of the symbol."
- **Ormeling (2002)**, "Name placement on maps" (UNGEGN training notes, pp. 139–140). **recommendation.**
  - For point symbols, "the favourite position is to its upper right". Directly beneath is "decidedly less effective". Exactly level to the left or right is "anathema". This seems to conflict with the Kern & Brewer reading of Imhof; the primary text would settle it.
  - Line features: "the names follow the object, and be parallel to it".
  - Minimum letter height is 1.5 mm. Each size step in a type hierarchy should be at least 20% larger to be noticeable. Use no more than 3 fonts.
- **Christensen, Marks & Shieber (1995)**, "An empirical study of algorithms for point-feature label placement", *ACM Transactions on Graphics* 14(3):203–232 ([MERL TR94-12](https://www.merl.com/publications/docs/TR94-12.pdf)). **formal method.**
  - The objective function scores (1) overlap of labels with features and other labels, (2) a priori preferences over 8 candidate positions (their Fig. 1 ranking), and (3) points left unlabeled.
  - The problem is NP-hard. Simulated annealing gave the best results, and discrete gradient descent did well for its cost.
  - They note Imhof's analysis is "descriptive, not prescriptive".
  - I could not read the exact Fig. 1 ranking from the text extraction. Confirm it from the PDF before encoding it.

**For line charts:** an end label is the line-feature case extended. Put it just to the right of the last point, vertically centered on it. Text should not overlap other labels or lines. When ends collide, nudge labels vertically, which is a small 1-D placement problem, rather than move them away from their line.

---

## 8. Thresholds a library could check on a rendered SVG

| Check | Threshold | Basis | Strength |
|---|---|---|---|
| Label overlap | No label box intersects another label box. No label box intersects a data mark other than its own series' end point. | Imhof's principle; Christensen et al. objective | formal; threshold is 0 overlap |
| Label belongs to its line | Let d_own be the distance from the label box to its own line's end, and d_other the distance to the nearest other series. Require d_other / d_own ≥ 1.5. | Kubovy et al. ratio, about 1.5 (dot lattices) | measured in lattices; extrapolated to labels |
| Group gap ratio | Gutter between facet panels ≥ 1.5 × the largest internal gap in a panel (for example, plot area to its axis labels). Between-group bar gap ≥ 1.5 × within-group gap. | Same | extrapolated |
| Panel alignment | Plot-area edges match within 1 px across each row (top and bottom) and each column (left and right). gestalt holds rows to the top edge only (ADR 0004, as amended). | Wilke §21.2 | recommendation; tolerance is my choice |
| Shared scales | Facet domains are identical, or the caption flags the difference. | Tufte EI p. 67; Wilke §21.1 | recommendation; exact check |
| Minimum panel height | Line-chart panel height ≥ 24 px. | Heer, Kong & Agrawala 2009 (24 px = 6.8 mm on a 14.1" 1024×768 screen) | measured |
| Aspect ratio | Rendered width/height lies within a band around the arc-length-banked ratio, or is about 1.5 when the data gives no shape. | Talbot 2011; Tufte p. 190 | formal method + recommendation; band width is my choice |
| Range-frame extent | The axis line runs from the data minimum to the data maximum, within 1 px. | Tufte VDQI p. 130 | recommendation; exact check |
| Series count | ≤ 8 colored series. Above that, require direct labels. ≤ 3 superimposed layers. | Wilke §19.1; Munzner ch. 12 | recommendation |
| Legend order | If a legend exists, its order matches the vertical order of the line ends. | Wilke §20.1; Huestegge & Philipp 2011 | measured effect; exact check |
| Grid subordinate to data | Grid contrast against the background is lower than the data mark contrast. | Tufte EI pp. 59–62 | recommendation |

---

## Candidates for gestalt

### Measurable on a rendered chart (good `check()` material)

1. **Label overlap = 0.** Compute bounding boxes of the text labels and line ends from the SVG. Pass or fail. This is the core of every label-placement method (Imhof; Christensen et al.).
2. **Label proximity ratio ≥ 1.5.** Each end label is at least 1.5 times closer to its own line end than to any other series. This rests on the measured proximity law (Kubovy et al. 1998). The 1.5 figure comes from dot lattices, so record that in the ADR.
3. **Panel alignment.** Plot-area rectangles in a facet grid share edges within 1 px (Wilke §21.2).
4. **Gutter ratio ≥ 1.5** between panels relative to the spacing inside a panel. This makes facets read as separate units that still form a set (proximity law). Bae & Watson show alignment alone is weak, so do not rely on it.
5. **Shared scale domains across facets** (Tufte; Wilke). This can be checked from the Vega-Lite spec (`resolve.scale`) as well as from the SVG tick labels.
6. **Panel height ≥ 24 px** for line small multiples (Heer et al. 2009, measured).
7. **Range-frame extent equals data extent** (Tufte p. 130).
8. **Legend order equals line-end order** when a legend is unavoidable (Huestegge & Philipp 2011, measured).
9. **Aspect ratio versus arc-length banking.** Report the banked ratio and the deviation from it. Since the perceptual optimum is disputed (Talbot 2012), make this a warning, not a failure.

### Defaults only (encode in the theme or chart builders, but do not check)

- Mute grids and context so data sits on the top layer (Tufte EI ch. 3; Wilke ch. 23). The repo's theme already does part of this.
- Order panels meaningfully: by time, or by value (Wilke §21.1).
- Put end labels to the right of the last point, vertically centered, in the series color, darker for text (Wilke ch. 20). For scatter labels, try upper right first (Ormeling, after Imhof).
- Default aspect ratio about 1.5:1 when the data gives no shape (Tufte p. 190). Lean wide rather than tall (Talbot 2012).
- Superimpose for a few series and local comparisons. Switch to small multiples for many series or global comparisons (Javed et al. 2010; Munzner ch. 12).
- Prefer a shared background region or box over alignment alone when a group must read as one unit (Palmer 1992; Bae & Watson 2014).
- Put the most important data at top left, and keep related views adjacent (Few 2006). This matters more for dashboards than for single charts.

### Gaps

- No source gives a measured best distance between a line end and its label, or a measured gutter width for small multiples.
- Ware's guideline text, Few's book chapters, Munzner's book chapter, Cleveland's 1988 paper and *Visualizing Data*, Palmer 1992's full text, Imhof 1975 and Milroy & Poulton 1978 were not reachable. Claims from them are abstract-level or secondhand, as marked above.
- The 1.5 proximity ratio is measured for dot lattices, not for text labels or chart panels.

## Sources

- Bae, J., Watson, B. (2014). Reinforcing Visual Grouping Cues to Communicate Complex Informational Structure. *IEEE TVCG* 20(12):1973–1982. https://vis.cs.ucdavis.edu/vis2014papers/TVCG/papers/1973_20tvcg12-bae-2346998.pdf
- Christensen, J., Marks, J., Shieber, S. (1995). An empirical study of algorithms for point-feature label placement. *ACM ToG* 14(3):203–232. https://www.merl.com/publications/docs/TR94-12.pdf
- Few, S. (2006). Common Pitfalls in Dashboard Design. Perceptual Edge. https://www.perceptualedge.com/articles/Whitepapers/Common_Pitfalls.pdf
- Han, S., Humphreys, G. W. (2003). Relationship between uniform connectedness and proximity in perceptual grouping. *Sci China C* 46(2):113–126. PubMed 18758702.
- Heer, J., Agrawala, M. (2006). Multi-Scale Banking to 45 Degrees. *IEEE TVCG* 12(5):701–708. https://homes.cs.washington.edu/~jheer/files/2006-Banking-InfoVis.pdf
- Heer, J., Kong, N., Agrawala, M. (2009). Sizing the Horizon. *CHI 2009*. https://idl.cs.washington.edu/files/2009-TimeSeries-CHI.pdf
- Heer, J. CSE442 Perception lecture slides (UW, 2025). https://courses.cs.washington.edu/courses/cse442/25au/lectures/CSE442-Perception.pdf
- Huestegge, L., Philipp, A. M. (2011). Effects of spatial compatibility on integration processes in graph comprehension. *Atten Percept Psychophys* 73(6):1903–1915. PubMed 21678020.
- Javed, W., McDonnel, B., Elmqvist, N. (2010). Graphical Perception of Multiple Time Series. *IEEE TVCG* 16(6):927–934. PubMed 20975129.
- Kubovy, M., Holcombe, A. O., Wagemans, J. (1998). On the lawfulness of grouping by proximity. *Cogn Psychol* 35(1):71–98. PubMed 9520318.
- Munzner, T. (2017). Ch 12: Facet Across Multiple Views, CPSC 547 slides. https://www.cs.ubc.ca/~tmm/courses/547-17/slides/facet-ballotmaps.pdf
- Ormeling, F. (2002). Name placement on maps. UNGEGN training course. https://unstats.un.org/unsd/geoinfo/ungegn/docs/Training/2002-Netherlands/17_ORMELING_Name%20placements%20on%20maps.pdf
- Palmer, S. E. (1992). Common region. *Cogn Psychol* 24(3):436–447. PubMed 1516361.
- Palmer, S. E., Rock, I. (1994). Rethinking perceptual organization. *Psychon Bull Rev* 1(1):29–55. PubMed 24203413.
- Palmer, S. E. (2002). Perceptual grouping: It's later than you think. *Curr Dir Psychol Sci* 11(3):101–106. https://palmerlab.berkeley.edu/pdf/Palmer.pdf
- Talbot, J., Gerth, J., Hanrahan, P. (2011). Arc Length-Based Aspect Ratio Selection. *IEEE TVCG* 17(12):2276–2282. https://tableau.com/sites/default/files/2023-01/infovis2011-talbot-arclengthbanking.pdf
- Talbot, J., Gerth, J., Hanrahan, P. (2012). An Empirical Model of Slope Ratio Comparisons. *IEEE TVCG* 18(12). https://tableau.com/sites/default/files/2023-01/infovis2012-talbot-modelratiocomparisons.pdf
- Tufte, E. R. (2001). *The Visual Display of Quantitative Information*, 2nd ed. Scan: https://ia800408.us.archive.org/15/items/tufte_visual_display_of_quantitative_information_low-res/tufte_visual_display_of_quantitative_information_low-res_text.pdf
- Tufte, E. R. (1990). *Envisioning Information*. Scan: https://www.stat.cmu.edu/~brian/rm/764-2016/week04/graphs%20and%20tables/tufte,%20edward%20-%20envisioning%20information.pdf
- Wagemans, J., et al. (2012). A Century of Gestalt Psychology in Visual Perception I. *Psychol Bull* 138(6):1172–1217. https://pmc.ncbi.nlm.nih.gov/articles/PMC3482144
- Wilke, C. O. (2019). *Fundamentals of Data Visualization*, chs. 19, 20, 21, 23, 24. https://clauswilke.com/dataviz/
