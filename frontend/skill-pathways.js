/* ============================================================================
 * Global Scouting Radar -- Interactive Skill Learning Pathways Pop-Up Cards
 * Triggered from Market Intel (Skill-Gap Roadmap & Market Telemetry bars).
 * Persists user learning progress & notes to gsr_skill_pathways_v1 (GSRStore).
 * ============================================================================ */
(function initGsrSkillPathways() {
  "use strict";

  if (window.GSRSkillPathways) return;

  const STORE_KEY = "gsr_skill_pathways_v1";

  const STATUS_OPTIONS = [
    { id: "not_started", label: "Not Started" },
    { id: "learning", label: "Learning" },
    { id: "portfolio_ready", label: "Portfolio Ready" }
  ];

  const ALIASES = {
    "hudl": "Hudl / SportsCode",
    "sportscode": "Hudl / SportsCode",
    "sports code": "Hudl / SportsCode",
    "instat": "Hudl / SportsCode",
    "hudl sportscode": "Hudl / SportsCode",
    "opta / stats perform": "Opta",
    "stats perform": "Opta",
    "metrica": "Metrica Tracking",
    "metrica sports": "Metrica Tracking",
    "tracking data": "Metrica Tracking",
    "optical tracking": "Metrica Tracking",
    "fa talent id l1": "FA Talent ID",
    "fa talent id l2": "FA Talent ID",
    "fa talent id level 1": "FA Talent ID",
    "fa talent id level 2": "FA Talent ID",
    "pfsa": "PFSA Scouting",
    "pfsa level 1": "PFSA Scouting",
    "pfsa level 2": "PFSA Scouting",
    "pfsa technical scouting": "PFSA Scouting",
    "uefa b": "UEFA Licence",
    "uefa a": "UEFA Licence",
    "uefa pro": "UEFA Licence",
    "uefa coaching": "UEFA Licence",
    "uefa b licence": "UEFA Licence",
    "uefa a licence": "UEFA Licence",
    "powerpoint": "PowerPoint / Presentation",
    "ms excel": "Excel",
    "microsoft excel": "Excel",
    "git": "Git / Software Engineering",
    "github": "Git / Software Engineering",
    "mplsoccer": "Data Visualization",
    "matplotlib": "Data Visualization",
    "seaborn": "Data Visualization",
    "scikit-learn": "Machine Learning",
    "deep learning": "Machine Learning",
    "pandas": "Python",
    "statsbombpy": "StatsBomb"
  };

  const CATALOG = {
    "Wyscout": {
      category: "Platform",
      cost: "$$ (Free 15-day trial / club licence)",
      time: "1-2 weekends",
      summary: "The default global video and scouting database used across EFL, European, and agency recruitment desks.",
      clubsTest: [
        "Building a 5-player positional shortlist using filters (age, contract expiry, progressive passes/90, minutes played) in under 20 minutes.",
        "Cutting a clean 6-8 clip playlist showing both on-ball strengths and off-ball defensive transition flaws.",
        "Explaining Wyscout event metric blind spots (e.g., why raw duel % misleads without team possession context)."
      ],
      brief: {
        title: "U23 Full-Back Shortlist & Video Breakdown",
        steps: "Export or compile a 5-player U23 shortlist from a target league (e.g., League One or Belgian Pro League), build a 1-page radar comparison + 6 timestamped match clips covering build-up, 1v1 defending, and recovery speed.",
        deliverable: "2-page PDF recruitment dossier + 90-second annotated clip reel."
      },
      links: [
        { label: "Hudl Wyscout Academy & Docs", url: "https://www.hudl.com/en_gb/products/wyscout" },
        { label: "Hudl Academy Free Courses", url: "https://academy.hudl.com/" }
      ]
    },
    "Hudl / SportsCode": {
      category: "Platform",
      cost: "$$ (Free Hudl Academy certs; macOS/Hudl Studio for Studio/SportsCode)",
      time: "1-3 weeks",
      summary: "Industry standard for live match coding, custom tagging windows, telestration, and post-match video workflows.",
      clubsTest: [
        "Designing a clean code window (hotkeys, lead/lag times, label modifiers for phase of play and outcome).",
        "Turning raw tagged instances into a 3-minute halftime or opposition-briefing presentation under time pressure.",
        "Exporting XML timelines so event tags sync cleanly with Python/Excel or Tableau dashboards."
      ],
      brief: {
        title: "Custom Code Window + Opposition Set-Piece Pack",
        steps: "Complete the free Hudl Academy SportsCode/Studio fundamentals modules, design a compact 14-button code window (open-source fallback: Nacsport Scout/Longomatch/OBS timestamps), tag 1 full match, and export an XML summary + 5-clip set-piece briefing.",
        deliverable: "Code window screenshot + exported XML summary table + 5-slide opposition deck."
      },
      links: [
        { label: "Hudl Academy (Free Certifications)", url: "https://academy.hudl.com/" },
        { label: "Hudl SportsCode Overview", url: "https://www.hudl.com/en_gb/products/sportscode" }
      ]
    },
    "StatsBomb": {
      category: "Data Provider",
      cost: "Free (Open Data & statsbombpy)",
      time: "1 weekend",
      summary: "High-granularity event + 360 freeze-frame data widely used by Premier League, Championship, and European analytics groups.",
      clubsTest: [
        "Querying nested JSON event schemas (pass recipient, under_pressure, freeze_frame locations, OBV/xG).",
        "Adjusting per-90 metrics for possession (PAdj tackles/interceptions) and minimum minute thresholds.",
        "Communicating statistical findings visually to non-technical scouts or head coaches."
      ],
      brief: {
        title: "360 Press-Resistance & Line-Breaking Pass Report",
        steps: "Pull free StatsBomb 360 competition data via statsbombpy, compute line-breaking passes under pressure per 90, and plot pitch-control / pass-sonars in mplsoccer for the top 3 midfield targets.",
        deliverable: "Reproducible Jupyter notebook + 2 high-contrast scouting plots."
      },
      links: [
        { label: "StatsBomb Open Data (GitHub)", url: "https://github.com/statsbomb/open-data" },
        { label: "statsbombpy Documentation", url: "https://github.com/statsbomb/statsbombpy" }
      ]
    },
    "Python": {
      category: "Programming",
      cost: "Free",
      time: "2-4 weeks (portfolio depth)",
      summary: "Core language for football data pipelines, scraping, statistical modeling, and automated scouting reports.",
      clubsTest: [
        "Writing clean, vectorized pandas/NumPy pipelines on messy multi-match JSON or CSV exports.",
        "Handling edge cases: missing coordinates, sub appearances, duplicate player IDs, and unit tests.",
        "Building automated visual templates (mplsoccer / Matplotlib) that generate club-ready reports in seconds."
      ],
      brief: {
        title: "Automated Match & Player Scouting Report Generator",
        steps: "Build a single CLI Python script that ingests a match ID from StatsBomb Open Data and outputs a clean 4-panel PNG tactical summary (xG timeline, passing network, progressive zones, top ball progressors).",
        deliverable: "GitHub repo with README, pytest unit check, and 2 sample PNG reports."
      },
      links: [
        { label: "Soccermatics Free Course (Python)", url: "https://soccermatics.readthedocs.io/en/latest/" },
        { label: "mplsoccer Documentation", url: "https://mplsoccer.readthedocs.io/en/latest/" }
      ]
    },
    "SQL": {
      category: "Programming",
      cost: "Free",
      time: "1-2 weekends",
      summary: "Essential for querying club data warehouses (PostgreSQL, BigQuery, Snowflake) housing multi-season event, tracking, and scouting tables.",
      clubsTest: [
        "Window functions (RANK, DENSE_RANK, PERCENT_RANK, rolling 5-match averages) partitioned by position and season.",
        "Multi-table JOINs across players, matches, events, and physical GPS tables without double-counting rows.",
        "Writing readable CTEs that filter sample sizes cleanly (e.g., >= 900 minutes, age <= 24)."
      ],
      brief: {
        title: "Recruitment Warehouse Query Pack (SQLite / Postgres)",
        steps: "Load 2 seasons of football match/player CSVs into SQLite or PostgreSQL and write 6 documented CTE queries: positional percentile ranks, rolling xG overperformance, minutes-adjusted defensive actions, and contract-year shortlist alerts.",
        deliverable: "Annotated .sql query cookbook + sample output CSVs."
      },
      links: [
        { label: "SQLBolt Interactive Exercises", url: "https://sqlbolt.com/" },
        { label: "Mode SQL Analytics Tutorial", url: "https://mode.com/sql-tutorial/" }
      ]
    },
    "Tableau": {
      category: "BI & Dashboards",
      cost: "Free (Tableau Public)",
      time: "1-2 weekends",
      summary: "Go-to interactive dashboarding tool for heads of recruitment, sporting directors, and academy leadership.",
      clubsTest: [
        "Building interactive player-comparison dashboards with dynamic position/league filters and percentile tooltips.",
        "Clean visual hierarchy: zero chart clutter, clear squad-benchmark reference lines, and mobile/iPad readability.",
        "Connecting clean pre-aggregated CSV/SQL extracts so dashboards load instantaneously in meetings."
      ],
      brief: {
        title: "Interactive Recruitment Shortlist & Squad Depth Dashboard",
        steps: "Publish a free Tableau Public workbook featuring a scatter plot (Progressive Carries vs Progressive Passes per 90), dynamic league/age filters, and a click-through player percentile card.",
        deliverable: "Live Tableau Public URL + crisp 16:9 screenshot for CV/Outreach."
      },
      links: [
        { label: "Tableau Public (Free)", url: "https://public.tableau.com/" },
        { label: "Tableau Free Training Videos", url: "https://www.tableau.com/learn/training" }
      ]
    },
    "Power BI": {
      category: "BI & Dashboards",
      cost: "Free (Power BI Desktop on Windows)",
      time: "1-2 weekends",
      summary: "Widely adopted across UK clubs running Microsoft 365 stacks for recruitment, academy KPIs, and medical/load reporting.",
      clubsTest: [
        "Modeling clean star schemas in Power Query (FactEvents / FactMatches linked to DimPlayer / DimClub).",
        "Writing DAX measures for per-90 rates, percentile ranks, and rolling form windows.",
        "Designing executive 1-screen club summaries that sporting directors can filter without touching code."
      ],
      brief: {
        title: "Club Recruitment & Squad Age-Profile Dashboard",
        steps: "Build a 2-page Power BI Desktop report: Page 1 shows squad age-curve vs minutes played; Page 2 lets a scout filter U24 transfer targets by role profile with DAX per-90 calculations.",
        deliverable: ".pbix file + exported PDF summary."
      },
      links: [
        { label: "Microsoft Learn: Power BI Path", url: "https://learn.microsoft.com/en-us/training/powerplatform/power-bi" },
        { label: "Power BI Desktop Download", url: "https://www.microsoft.com/en-us/power-platform/products/power-bi/desktop" }
      ]
    },
    "FA Talent ID": {
      category: "Badge",
      cost: "Free (Level 1) / $$ (Level 2)",
      time: "1 day (L1) / 2-4 weeks (L2)",
      summary: "Baseline English FA qualification explicitly requested on many UK academy and EFL recruitment analyst/scout job specs.",
      clubsTest: [
        "Structured 4-corner player profiling (Technical/Tactical, Physical, Psychological, Social).",
        "Writing objective, evidence-backed scouting reports instead of vague subjective labels.",
        "Understanding EPPP academy age-phase demands and club playing-style fit."
      ],
      brief: {
        title: "4-Corner Live Match Scouting Dossier",
        steps: "Complete the free England Football Learning Talent ID Level 1 course online, then write two standardized 4-corner scouting reports on U21/EFL prospects detailing role fit, ceiling, and immediate development gaps.",
        deliverable: "FA Talent ID L1 certificate + 2 structured club-ready PDF scout reports."
      },
      links: [
        { label: "England Football Learning: Talent ID", url: "https://learn.englandfootball.com/courses/talent-id" }
      ]
    },
    "PFSA Scouting": {
      category: "Badge",
      cost: "$ - $$ (Self-paced online)",
      time: "1-2 weekends",
      summary: "Recognized commercial scouting pathway covering opposition analysis, technical scouting, and live/video reporting workflows.",
      clubsTest: [
        "Turning raw match notes into a concise 1-page Verdict + Squad Fit recommendation.",
        "Combining video review with live-scouting observations (off-ball scanning, body language, communication).",
        "Presenting opposition strengths/weaknesses clearly to coaching staff."
      ],
      brief: {
        title: "Opposition + Target Player Dual Scouting Pack",
        steps: "Produce a matched pair of reports from one fixture: a 1-page team tactical profile (in/out of possession shapes, transitions) and an individual technical scout report with a clear Sign / Monitor / Pass verdict.",
        deliverable: "Combined 2-page PDF scouting pack."
      },
      links: [
        { label: "PFSA Scouting Courses", url: "https://thepfsa.co.uk/football-scouting-courses/" }
      ]
    },
    "UEFA Licence": {
      category: "Badge",
      cost: "$$ - $$$ (FA / National Association)",
      time: "3-9 months",
      summary: "Coaching licence (UEFA C / B / A) valued heavily for opposition analysis, first-team analyst, and recruitment roles that sit close to coaches.",
      clubsTest: [
        "Translating tactical observations into actionable training-pitch language coaches immediately understand.",
        "Diagnosing pressing traps, rest-defence structure, and game-state adjustments.",
        "Collaborating credibly inside daily matchday and training-ground workflows."
      ],
      brief: {
        title: "Coach-Facing Tactical Problem & Session Solution",
        steps: "Pick one recurring tactical issue from a recent match (e.g., defending wide overloads vs a 3-2-5 build-up), diagnose it in 4 annotated stills, and pair it with a 1-page coach-facing adjustment brief.",
        deliverable: "4-slide coach-ready tactical adjustment deck."
      },
      links: [
        { label: "England Football Learning: Coaching Pathway", url: "https://learn.englandfootball.com/courses/football" }
      ]
    },
    "Metrica Tracking": {
      category: "Data Provider",
      cost: "Free (Metrica Open Sample Data + Play Basic)",
      time: "1-2 weekends",
      summary: "25 Hz optical player/ball tracking data enabling pitch control, off-ball runs, pressing speed, and spatial value models.",
      clubsTest: [
        "Synchronizing tracking frames with event timestamps and normalizing pitch coordinates across halves.",
        "Computing player velocities, accelerations, and Voronoi / pitch-control surfaces accurately.",
        "Explaining how off-ball spatial creation adds value invisible in event-only data."
      ],
      brief: {
        title: "Off-Ball Spatial Generation & Pitch Control Demo",
        steps: "Load Metrica Sports open sample tracking games in Python (kloppy or pandas), visualize a 10-second build-up sequence with velocity vectors and Voronoi/pitch-control zones, and quantify space opened by an off-ball run.",
        deliverable: "Animated GIF/MP4 sequence + 1-page spatial methodology note."
      },
      links: [
        { label: "Metrica Sports Sample Tracking Data", url: "https://github.com/metrica-sports/sample-data" },
        { label: "Kloppy Football Data Standardizer", url: "https://kloppy.pysport.org/" }
      ]
    },
    "SkillCorner": {
      category: "Data Provider",
      cost: "Free (SkillCorner Open Broadcast Tracking Sample)",
      time: "1 weekend",
      summary: "Broadcast-derived physical & off-ball tracking data (HI runs, sprints, off-ball runs, pressing pressure) widely used in recruitment.",
      clubsTest: [
        "Evaluating whether a prospect's physical output (high-speed running, sprint count) translates up a league tier.",
        "Combining off-ball run types (runs in behind, overlapping, coming short) with tactical role fit.",
        "Handling broadcast camera visibility gaps cleanly in aggregation."
      ],
      brief: {
        title: "Physical & Off-Ball Translation Benchmark",
        steps: "Explore SkillCorner's open broadcast tracking sample via kloppy/Python, compute high-intensity run profiles by position, and build a 1-page 'Physical Translation Risk' visual for scouting.",
        deliverable: "Python notebook + 1-page physical profile visual."
      },
      links: [
        { label: "SkillCorner Open Data (GitHub)", url: "https://github.com/SkillCorner/opendata" }
      ]
    },
    "Opta": {
      category: "Data Provider",
      cost: "Free (via FBref / Opta Analyst learning)",
      time: "1 weekend",
      summary: "Stats Perform / Opta event feeds powering most Premier League, EFL, and broadcast analytics pipelines.",
      clubsTest: [
        "Understanding Opta qualifier IDs (open play vs set-piece, progressive carries, sequences, shot-creating actions).",
        "Cross-checking definitions when comparing Opta metrics against StatsBomb or Wyscout feeds.",
        "Turning raw match metrics into clear recruitment percentiles."
      ],
      brief: {
        title: "Multi-League Positional Percentile Benchmark",
        steps: "Build a clean positional benchmark table comparing 6 targets across Opta-derived per-90 KPIs (progressive passing, ball recoveries, SCA, xA) with explicit league-strength caveats.",
        deliverable: "1-page benchmark scorecard + methodology notes."
      },
      links: [
        { label: "The Analyst (Opta Data Stories)", url: "https://theanalyst.com/" },
        { label: "Stats Perform Football Solutions", url: "https://www.statsperform.com/team-performance/football/" }
      ]
    },
    "R": {
      category: "Programming",
      cost: "Free",
      time: "2-3 weeks",
      summary: "Statistical modeling and visualization language (tidyverse, ggplot2, worldfootballR) favored in sports science and academic-leaning club teams.",
      clubsTest: [
        "Data wrangling with dplyr/tidyr and publication-grade visuals in ggplot2.",
        "Fitting hierarchical/mixed-effects or generalized additive models for player aging curves and load.",
        "Reproducible Quarto / RMarkdown automated club scouting reports."
      ],
      brief: {
        title: "Quarto Automated Scouting Sheet in R",
        steps: "Use worldfootballR + ggplot2 + Quarto to generate a parameterized 1-page HTML/PDF player scouting report with positional percentile bars.",
        deliverable: "Parameterized .qmd script + rendered PDF sample."
      },
      links: [
        { label: "R for Data Science (Free Book)", url: "https://r4ds.hadley.nz/" },
        { label: "worldfootballR Package", url: "https://jaseziv.github.io/worldfootballR/" }
      ]
    },
    "Excel": {
      category: "BI & Dashboards",
      cost: "Free (Web / LibreOffice) or Microsoft 365",
      time: "1 weekend",
      summary: "Still the universal interchange format on club recruitment desks for shadow squads, budgets, and quick shortlist ranking.",
      clubsTest: [
        "Clean Power Query ingestion + XLOOKUP / INDEX-MATCH without brittle hard-coded cell links.",
        "Building weighted Z-score or percentile role-fit calculators that scouts can tweak live.",
        "Conditional formatting and print-ready shadow squad views."
      ],
      brief: {
        title: "Dynamic Shadow Squad & Role-Fit Workbook",
        steps: "Build a 3-tab Excel/Power Query workbook: Raw Data ingest, Weighted Role-Score Engine (with editable weight sliders), and a 1-page Shadow Squad depth chart.",
        deliverable: ".xlsx template + 1-page PDF export."
      },
      links: [
        { label: "Microsoft Excel Power Query Docs", url: "https://learn.microsoft.com/en-us/power-query/" }
      ]
    },
    "TransferRoom": {
      category: "Platform",
      cost: "Club / Agency Access Only (Learn workflow via free resources)",
      time: "1 evening",
      summary: "B2B football transfer marketplace used by sporting directors and recruitment heads to source available loans, sales, and market valuations.",
      clubsTest: [
        "Understanding market liquidity: wage structure, loan availability, contract expiry windows, and agent workflows.",
        "Matching data/video shortlists to realistic acquisition feasibility (fee + salary + work permit/GBE).",
        "Structuring concise player pitches that answer 'Why available, why now, why our budget?'."
      ],
      brief: {
        title: "Feasibility-First Transfer Market Brief",
        steps: "Pair a 3-player shortlist with contract expiry dates, realistic fee/loan structure, GBE/work-permit eligibility notes, and resale upside.",
        deliverable: "1-page Executive Acquisition Feasibility Brief."
      },
      links: [
        { label: "TransferRoom Platform Overview", url: "https://www.transferroom.com/" }
      ]
    },
    "Video Analysis": {
      category: "Analysis Workflow",
      cost: "Free (OBS / LongoMatch / KlipDraw trial)",
      time: "1-2 weekends",
      summary: "Core match-analysis skill: breaking game phases into clear, coach-aligned clips with concise telestration.",
      clubsTest: [
        "Selecting 5-8 decisive clips (under 2.5 minutes total) instead of dumping 25 unedited moments.",
        "Using clean visual cues (arrows, shaded zones, pause frames) that highlight spacing and decision triggers.",
        "Structuring briefings around 3 clear takeaways: What happened, Why it happened, How we exploit/fix it."
      ],
      brief: {
        title: "2-Minute Opposition Pre-Match Video Brief",
        steps: "Clip 6 sequences from a single team's build-up and high press, add clean freeze-frame annotations highlighting passing lanes and triggers, and write a 3-bullet executive caption.",
        deliverable: "2-minute MP4 clip reel + 1-page companion summary."
      },
      links: [
        { label: "Hudl Academy Free Video Courses", url: "https://academy.hudl.com/" }
      ]
    },
    "Video Coding & Telestration": {
      category: "Analysis Workflow",
      cost: "Free - $$ (Hudl Studio / KlipDraw / TacticalPad)",
      time: "1 weekend",
      summary: "Live match tagging paired with broadcast-grade visual overlays (player spotlights, passing corridors, defensive lines).",
      clubsTest: [
        "Consistent, minimal telestration style (2-3 colors max, synchronized with clip pacing).",
        "Fast turnaround from final whistle to coach-ready clip package.",
        "Linking coded event labels cleanly to video timestamps."
      ],
      brief: {
        title: "Annotated Pressing Trap Breakdown (5 Clips)",
        steps: "Produce 5 short (15-20s) annotated clips showing how a team triggers its press, highlighting cover shadows and ball-near compactness with consistent visual styling.",
        deliverable: "5 annotated clips + style legend."
      },
      links: [
        { label: "Hudl Studio Telestration Guide", url: "https://www.hudl.com/en_gb/products/studio" }
      ]
    },
    "Keynote": {
      category: "Presentation",
      cost: "Free on macOS/iPadOS (iCloud Web free on Windows)",
      time: "1 evening",
      summary: "Apple's presentation suite used heavily in UK/European first-team analyst rooms on MacBooks for smooth embedded match video playback.",
      clubsTest: [
        "Embedding multiple HD video clips with seamless auto-play, trim points, and zero lag during live team meetings.",
        "Using Magic Move transitions to animate formation shifts and set-piece rotations cleanly.",
        "Exporting clean backup PDF/MP4 packages for coaches on iPads."
      ],
      brief: {
        title: "5-Slide Opposition Deck in Keynote (or iCloud Web)",
        steps: "Open free Keynote for iCloud in your browser, build a 5-slide opposition briefing (Lineup, Build-Up, Pressing Triggers, Set Pieces, Key Threat) with clean tactical diagrams and embedded clips.",
        deliverable: "Keynote deck + exported PDF."
      },
      links: [
        { label: "Apple Keynote User Guide", url: "https://support.apple.com/en-gb/guide/keynote/welcome/mac" },
        { label: "Keynote on iCloud (Free Web Access)", url: "https://www.icloud.com/keynote" }
      ]
    },
    "PowerPoint / Presentation": {
      category: "Presentation",
      cost: "Free (Web / Google Slides) or Microsoft 365",
      time: "1 evening",
      summary: "Executive storytelling skill translating scouting video and data into concise 5-slide decisions for sporting directors and coaches.",
      clubsTest: [
        "Leading every slide with the conclusion ('Target X upgrades progressive carries by +38%') rather than a raw chart title.",
        "Eliminating walls of text: scannable 15-second slides built for busy head coaches.",
        "Consistent club-grade visual polish and clean PDF export."
      ],
      brief: {
        title: "Executive 5-Slide Recruitment Recommendation",
        steps: "Distill a full player evaluation into 5 crisp slides: Squad Need, Shortlist Funnel, Target Profile & Data, Video Evidence, and Acquisition Risk/Verdict.",
        deliverable: "5-slide PDF deck."
      },
      links: [
        { label: "Storytelling with Data (Free Guides)", url: "https://www.storytellingwithdata.com/blog" }
      ]
    },
    "Data Visualization": {
      category: "Analytics",
      cost: "Free",
      time: "1-2 weekends",
      summary: "Designing clear pitch maps, radar charts, passing networks, and scatter plots that coaches understand in five seconds.",
      clubsTest: [
        "Choosing the right visual encoding (beeswarms/percentiles for recruitment, pitch maps for tactics).",
        "Explicit sample-size labels, clear colorblind-safe contrast, and zero chartjunk.",
        "Cohesive typography and branding across a multi-chart report."
      ],
      brief: {
        title: "3-Chart Tactical & Recruitment Visual Suite",
        steps: "Create 3 cohesive plots for one match/player using mplsoccer or Tableau: a Pass Sonar/Network, a Progressive Carry Map, and a Positional Percentile Beeswarm.",
        deliverable: "3 high-DPI PNG charts with concise annotations."
      },
      links: [
        { label: "mplsoccer Gallery", url: "https://mplsoccer.readthedocs.io/en/latest/gallery/index.html" }
      ]
    },
    "Machine Learning": {
      category: "Analytics & AI",
      cost: "Free",
      time: "2-4 weeks",
      summary: "Predictive football modeling (xG, xT/VAEP, player similarity embeddings, league-translation models, and injury/load forecasting).",
      clubsTest: [
        "Preventing data leakage with strict season/match-level train/validation splits.",
        "Evaluating probabilistic models with Brier score / log-loss and calibration curves instead of raw accuracy.",
        "Explaining model uncertainty and feature importance clearly to football decision-makers."
      ],
      brief: {
        title: "Calibrated Expected Threat / Player Similarity Model",
        steps: "Train a scikit-learn or XGBoost model on StatsBomb open data (e.g., pass completion probability or positional similarity clustering), validate across held-out competitions, and report calibration + top surprising player comps.",
        deliverable: "GitHub repo + calibration plot + 1-page non-technical summary."
      },
      links: [
        { label: "scikit-learn User Guide", url: "https://scikit-learn.org/stable/user_guide.html" },
        { label: "Friends of Tracking (YouTube Archive)", url: "https://www.youtube.com/@friendsoftracking755" }
      ]
    },
    "PyTorch": {
      category: "Analytics & AI",
      cost: "Free",
      time: "2-4 weeks",
      summary: "Deep learning & graph neural network framework used in R&D football analytics (STGNNs, pass-value nets, trajectory prediction).",
      clubsTest: [
        "Building clean PyTorch / PyTorch Geometric data loaders for multi-agent tracking graphs.",
        "Benchmarking neural models honestly against strong gradient-boosted baselines.",
        "Writing clean reproducible training loops with deterministic seeds and automated tests."
      ],
      brief: {
        title: "Tracking Graph Pass-Value Mini-Benchmark",
        steps: "Convert 100 tracking possessions into Delaunay/k-NN player graphs in PyTorch Geometric, train a compact GNN baseline vs Logistic/XGBoost, and publish an honest accuracy + latency comparison.",
        deliverable: "Clean PyTorch repo + benchmark table."
      },
      links: [
        { label: "PyTorch Tutorials", url: "https://pytorch.org/tutorials/" },
        { label: "PyTorch Geometric Docs", url: "https://pytorch-geometric.readthedocs.io/" }
      ]
    },
    "Live Scouting": {
      category: "Scouting",
      cost: "Free - $ (Match tickets)",
      time: "1-2 weekends",
      summary: "In-stadium player evaluation capturing off-camera habits: pre-scan frequency, communication, recovery runs, and temperament.",
      clubsTest: [
        "Capturing insights video cameras miss (warm-up intensity, reaction after errors, off-ball positioning outside the broadcast frame).",
        "Calibrating player level accurately against the speed and physicality of the target division.",
        "Delivering timely, concise post-match reports with clear Sign / Monitor / Discard grades."
      ],
      brief: {
        title: "In-Person Live Match Shadow Report",
        steps: "Attend a local EFL, National League, or U21 fixture, focus exclusively on 2 players in the same tactical duel for 90 minutes, and write a structured report highlighting 3 off-camera observations.",
        deliverable: "1-page Live Match Scouting Report PDF."
      },
      links: [
        { label: "England Football Learning: Talent ID", url: "https://learn.englandfootball.com/courses/talent-id" }
      ]
    },
    "Spatial / Tactical Analysis": {
      category: "Tactics",
      cost: "Free",
      time: "1-2 weekends",
      summary: "Connecting team shapes (3-2-5, 4-4-2 mid-block, pressing traps) to space occupation and player role profiles.",
      clubsTest: [
        "Explaining why a tactical pattern works rather than just naming a starting formation.",
        "Identifying how a player's club system inflates or suppresses their statistical output.",
        "Recommending clear tactical counters or role fits."
      ],
      brief: {
        title: "System-Fit Tactical Breakdown",
        steps: "Analyze how a specific club builds out against a high press, illustrate the 3 key spatial triggers, and profile the exact midfielder/defender attributes required to thrive in that system.",
        deliverable: "2-page illustrated tactical brief."
      },
      links: [
        { label: "Coaches' Voice Academy Guides", url: "https://www.coachesvoice.com/" }
      ]
    },
    "Git / Software Engineering": {
      category: "Engineering",
      cost: "Free",
      time: "1-2 weekends",
      summary: "Production software hygiene (Git branching, pytest, CI/CD, APIs, Docker) that separates research scripts from club-ready analytics platforms.",
      clubsTest: [
        "Writing modular Python packages with automated pytest suites and clean Git history.",
        "Designing resilient scrapers/APIs with error handling, caching, and zero leaked secrets.",
        "Documenting setup steps so another analyst can run your code on day one."
      ],
      brief: {
        title: "Productionized Football Data Pipeline",
        steps: "Package an existing football analysis script with a clean CLI, pytest suite, GitHub Actions CI check, and structured README.",
        deliverable: "Green-CI GitHub repository."
      },
      links: [
        { label: "Git Official Handbook", url: "https://git-scm.com/book/en/v2" }
      ]
    },
    "BASES / UKSCA": {
      category: "Badge",
      cost: "$$ - $$$",
      time: "3-6 months",
      summary: "UK sports science and strength & conditioning accreditation required primarily for physical performance and sports science analyst roles.",
      clubsTest: [
        "Integrating GPS physical load data (HSR, sprint distance, ACWR) with injury-risk communication.",
        "Translating sports science telemetry into practical daily training recommendations."
      ],
      brief: {
        title: "Matchday-to-Matchday GPS Load Summary",
        steps: "Create a mock microcycle load dashboard (MD-4 to MD+1) showing high-speed running thresholds and red-flag fatigue alerts for coaching staff.",
        deliverable: "1-page Load Management Dashboard visual."
      },
      links: [
        { label: "BASES Accreditation Pathway", url: "https://www.bases.org.uk/" },
        { label: "UKSCA Accreditation", url: "https://www.uksca.org.uk/" }
      ]
    }
  };

  let activeSkill = null;
  let activeContext = null;

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function canonicalName(rawName) {
    const clean = String(rawName || "").replace(/\s+/g, " ").trim();
    if (!clean) return "";
    if (CATALOG[clean]) return clean;
    const lc = clean.toLowerCase();
    if (ALIASES[lc]) return ALIASES[lc];
    const keys = Object.keys(CATALOG);
    for (let i = 0; i < keys.length; i++) {
      if (keys[i].toLowerCase() === lc) return keys[i];
    }
    return clean;
  }

  function getProgressMap() {
    try {
      if (window.GSRStore && typeof window.GSRStore.get === "function") {
        const v = window.GSRStore.get(STORE_KEY, {});
        return (v && typeof v === "object" && !Array.isArray(v)) ? v : {};
      }
      const raw = JSON.parse(localStorage.getItem(STORE_KEY) || "{}");
      return (raw && typeof raw === "object" && !Array.isArray(raw)) ? raw : {};
    } catch (_) {
      return {};
    }
  }

  function saveProgressEntry(skillName, patch) {
    const key = canonicalName(skillName);
    if (!key) return null;
    const map = Object.assign({}, getProgressMap());
    const prev = (map[key] && typeof map[key] === "object") ? map[key] : { status: "not_started", notes: "" };
    const next = Object.assign({}, prev, patch || {}, { updated_utc: new Date().toISOString() });
    map[key] = next;
    try {
      if (window.GSRStore && typeof window.GSRStore.set === "function") {
        window.GSRStore.set(STORE_KEY, map);
      } else {
        localStorage.setItem(STORE_KEY, JSON.stringify(map));
      }
    } catch (_) {}
    try {
      window.dispatchEvent(new CustomEvent("gsr-skill-pathway-updated", { detail: { skill: key, entry: next } }));
    } catch (_) {}
    return next;
  }

  function getProgress(skillName) {
    const key = canonicalName(skillName);
    const map = getProgressMap();
    const e = map[key];
    if (e && typeof e === "object") {
      return {
        status: STATUS_OPTIONS.some((x) => x.id === e.status) ? e.status : "not_started",
        notes: String(e.notes || "")
      };
    }
    return { status: "not_started", notes: "" };
  }

  function getPathway(rawName, extraCtx) {
    const canon = canonicalName(rawName);
    const curated = CATALOG[canon];
    if (curated) {
      return Object.assign({ name: canon, curated: true }, curated);
    }
    const cat = (extraCtx && extraCtx.category) || "Tool / Skill";
    const q = encodeURIComponent(canon + " football analytics scouting workflow");
    return {
      name: canon || "Skill",
      curated: false,
      category: cat,
      cost: "Varies (check official provider)",
      time: "1-2 weekends",
      summary: "Emerging or specialist football requirement surfaced directly from live club job descriptions.",
      clubsTest: [
        "Demonstrating hands-on fluency with " + canon + " in a real football recruitment or match-analysis workflow.",
        "Explaining concrete strengths, limits, and how " + canon + " integrates with club video and data pipelines.",
        "Presenting a concise, coach-ready output rather than raw tool dumps."
      ],
      brief: {
        title: canon + " Football Applied Mini-Case",
        steps: "Document a repeatable workflow showing how you apply " + canon + " to answer a specific football scouting or opposition-analysis question using public match data or video.",
        deliverable: "1-page PDF case study + screenshot or reproducible notebook."
      },
      links: [
        { label: "Search Official " + canon + " Guides", url: "https://www.google.com/search?q=" + q }
      ]
    };
  }

  function injectStyles() {
    if (document.getElementById("gsrSkillPathwaysStyles")) return;
    const st = document.createElement("style");
    st.id = "gsrSkillPathwaysStyles";
    st.textContent = `
      .gsr-sp-trigger {
        display: inline-flex; align-items: center; gap: 4px;
        padding: 2px 8px; border-radius: 999px; cursor: pointer;
        font-size: 10px; font-weight: 800;
        background: var(--gsr-accent-soft); border: 1px solid var(--gsr-accent-border);
        color: var(--gsr-text-primary); transition: background 0.12s ease;
      }
      .gsr-sp-trigger:hover {
        background-color: var(--gsr-accent); background-image: linear-gradient(135deg, var(--gsr-accent), var(--gsr-accent-2));
        color: var(--gsr-accent-on-fill);
      }
      .gsr-sp-prog-pill {
        font-size: 9.5px; font-weight: 800; padding: 1px 6px; border-radius: 999px;
      }
      .gsr-sp-prog-pill.learning {
        background: var(--gsr-warn-bg); border: 1px solid var(--gsr-warn-border); color: var(--gsr-warn-text);
      }
      .gsr-sp-prog-pill.portfolio_ready {
        background: var(--gsr-ok-bg); border: 1px solid var(--gsr-ok-border); color: var(--gsr-ok-text);
      }
      .gsr-bar-name.gsr-sp-clickable {
        cursor: pointer; text-decoration: underline dotted transparent;
      }
      .gsr-bar-name.gsr-sp-clickable:hover {
        text-decoration-color: currentColor;
      }

      #gsrSkillPathwayBackdrop {
        position: fixed; inset: 0; z-index: 10420;
        background: rgba(5, 7, 14, 0.62); backdrop-filter: blur(4px);
        display: none; align-items: center; justify-content: center; padding: 18px;
      }
      #gsrSkillPathwayBackdrop.open { display: flex; }
      #gsrSkillPathwayModal {
        width: min(680px, 95vw); max-height: 86vh; overflow: hidden;
        display: flex; flex-direction: column;
        background-color: var(--gsr-bg-modal); background-image: var(--gsr-surface-overlay);
        border: 1.5px solid var(--gsr-border-strong); border-radius: var(--gsr-radius-card, 13px);
        box-shadow: var(--gsr-shadow-modal); color: var(--gsr-text-primary);
      }
      .gsr-sp-hdr {
        padding: 13px 16px; border-bottom: 1px solid var(--gsr-border-subtle);
        background: var(--gsr-bg-elevated);
        display: flex; align-items: flex-start; justify-content: space-between; gap: 10px;
      }
      .gsr-sp-title { margin: 0; font-size: 16px; font-weight: 800; color: var(--gsr-text-primary); }
      .gsr-sp-meta { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
      .gsr-sp-chip {
        font-size: 10px; font-weight: 800; padding: 2px 8px; border-radius: 999px;
        background: var(--gsr-pill-bg); border: 1px solid var(--gsr-pill-border); color: var(--gsr-text-secondary);
      }
      .gsr-sp-chip.market {
        background: var(--gsr-accent-soft); border-color: var(--gsr-accent-border); color: var(--gsr-text-primary);
      }
      .gsr-sp-chip.unlock {
        background: var(--gsr-ok-bg); border-color: var(--gsr-ok-border); color: var(--gsr-ok-text);
      }
      .gsr-sp-body {
        padding: 14px 16px; overflow-y: auto; display: flex; flex-direction: column; gap: 12px;
      }
      .gsr-sp-summary {
        margin: 0; font-size: 12px; line-height: 1.5; color: var(--gsr-text-secondary);
      }
      .gsr-sp-card {
        padding: 11px 13px; border-radius: 10px;
        background: var(--gsr-bg-surface); border: 1px solid var(--gsr-border-subtle);
        display: flex; flex-direction: column; gap: 6px;
      }
      .gsr-sp-card h4 {
        margin: 0; font-size: 11px; font-weight: 800; text-transform: uppercase;
        letter-spacing: 0.05em; color: var(--gsr-text-secondary);
      }
      .gsr-sp-list {
        margin: 0; padding-left: 17px; display: flex; flex-direction: column; gap: 5px;
        font-size: 12px; line-height: 1.45; color: var(--gsr-text-primary);
      }
      .gsr-sp-seg {
        display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px;
      }
      .gsr-sp-seg button {
        padding: 6px 8px; border-radius: 8px; font-size: 11px; font-weight: 800; cursor: pointer;
        border: 1px solid var(--gsr-border-strong); background: var(--gsr-bg-elevated);
        color: var(--gsr-text-primary);
      }
      .gsr-sp-seg button.active {
        background-color: var(--gsr-accent); background-image: linear-gradient(135deg, var(--gsr-accent), var(--gsr-accent-2));
        border-color: var(--gsr-accent-border); color: var(--gsr-accent-on-fill);
      }
      #gsrSpNotes {
        width: 100%; box-sizing: border-box; min-height: 54px; resize: vertical;
        padding: 7px 9px; border-radius: 8px; font-size: 11.5px; font-family: inherit;
        background: var(--gsr-bg-input); color: var(--gsr-text-primary);
        border: 1px solid var(--gsr-border-strong); outline: none;
      }
      #gsrSpNotes:focus { border-color: var(--gsr-accent-border); }
      .gsr-sp-links { display: flex; flex-wrap: wrap; gap: 6px; }
      .gsr-sp-link {
        display: inline-flex; align-items: center; gap: 4px;
        padding: 5px 10px; border-radius: 8px; font-size: 11px; font-weight: 800;
        text-decoration: none; background: var(--gsr-bg-elevated);
        border: 1px solid var(--gsr-border-strong); color: var(--gsr-text-primary);
      }
      .gsr-sp-link:hover { border-color: var(--gsr-accent-border); background: var(--gsr-accent-soft); }
      .gsr-sp-ftr {
        padding: 10px 16px; border-top: 1px solid var(--gsr-border-subtle);
        background: var(--gsr-bg-elevated);
        display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px;
      }
      .gsr-sp-btn {
        padding: 6px 12px; border-radius: 8px; font-size: 11.5px; font-weight: 800; cursor: pointer;
        border: 1px solid var(--gsr-border-strong); background: var(--gsr-bg-surface); color: var(--gsr-text-primary);
      }
      .gsr-sp-btn.primary {
        background-color: var(--gsr-accent); background-image: linear-gradient(135deg, var(--gsr-accent), var(--gsr-accent-2));
        border-color: var(--gsr-accent-border); color: var(--gsr-accent-on-fill);
      }
      .gsr-sp-role-row { display: flex; flex-wrap: wrap; gap: 5px; }
      .gsr-sp-role-btn {
        padding: 4px 8px; border-radius: 7px; font-size: 10.5px; font-weight: 700; cursor: pointer;
        background: var(--gsr-bg-elevated); border: 1px solid var(--gsr-border-strong); color: var(--gsr-text-primary);
      }
      .gsr-sp-role-btn:hover { border-color: var(--gsr-accent-border); background: var(--gsr-accent-soft); }
    `;
    document.head.appendChild(st);
  }

  function ensureModal() {
    injectStyles();
    let bd = document.getElementById("gsrSkillPathwayBackdrop");
    if (!bd) {
      bd = document.createElement("div");
      bd.id = "gsrSkillPathwayBackdrop";
      bd.innerHTML = '<div id="gsrSkillPathwayModal" role="dialog" aria-modal="true" aria-labelledby="gsrSpTitle"></div>';
      document.body.appendChild(bd);
      bd.addEventListener("click", (ev) => {
        if (ev.target === bd) close();
      });
    }
    return bd;
  }

  function renderModal() {
    if (!activeSkill) return;
    const bd = ensureModal();
    const modal = document.getElementById("gsrSkillPathwayModal");
    const pw = getPathway(activeSkill, activeContext || {});
    const prog = getProgress(pw.name);
    const ctx = activeContext || {};

    const rolesCount = Number(ctx.roles_count || 0);
    const pctMarket = ctx.pct_of_market != null ? Number(ctx.pct_of_market) : null;
    const unlockCount = Number(ctx.unlock_1gap_count || 0);
    const rolesList = Array.isArray(ctx.roles) ? ctx.roles.slice(0, 6) : [];

    const marketChip = rolesCount > 0
      ? '<span class="gsr-sp-chip market">' + esc(rolesCount) + " live role(s)" + (pctMarket != null ? (" \u00b7 " + esc(pctMarket) + "% of market") : "") + "</span>"
      : "";
    const unlockChip = unlockCount > 0
      ? '<span class="gsr-sp-chip unlock">+' + esc(unlockCount) + " Instant 0-Gap Unlock</span>"
      : "";

    const segHtml = STATUS_OPTIONS.map((opt) =>
      '<button type="button" class="' + (prog.status === opt.id ? "active" : "") + '" data-sp-status="' + opt.id + '">' +
        esc(opt.label) + (prog.status === opt.id ? " \u2713" : "") +
      "</button>"
    ).join("");

    const linksHtml = (pw.links || []).map((lk) =>
      '<a class="gsr-sp-link" href="' + esc(lk.url) + '" target="_blank" rel="noopener noreferrer">' + esc(lk.label) + " \u2197</a>"
    ).join("");

    const rolesHtml = rolesList.length
      ? '<div class="gsr-sp-card">' +
          "<h4>Live Clubs Requesting " + esc(pw.name) + "</h4>" +
          '<div class="gsr-sp-role-row">' +
            rolesList.map((r) =>
              '<button type="button" class="gsr-sp-role-btn" data-sp-jump-rid="' + esc(r.id || "") + '">' +
                esc(r.org || "Club") + " \u2014 " + esc(String(r.title || "").slice(0, 32)) +
              "</button>"
            ).join("") +
          "</div>" +
        "</div>"
      : "";

    modal.innerHTML =
      '<div class="gsr-sp-hdr">' +
        "<div>" +
          '<h3 class="gsr-sp-title" id="gsrSpTitle">' + esc(pw.name) + " \u2014 Learning Pathway</h3>" +
          '<div class="gsr-sp-meta">' +
            '<span class="gsr-sp-chip">' + esc(pw.category) + "</span>" +
            '<span class="gsr-sp-chip">Cost: ' + esc(pw.cost) + "</span>" +
            '<span class="gsr-sp-chip">Ramp: ' + esc(pw.time) + "</span>" +
            marketChip +
            unlockChip +
          "</div>" +
        "</div>" +
        '<button type="button" class="gsr-sp-btn" id="gsrSpCloseBtn" aria-label="Close">\u00d7</button>' +
      "</div>" +
      '<div class="gsr-sp-body">' +
        '<p class="gsr-sp-summary">' + esc(pw.summary) + "</p>" +
        '<div class="gsr-sp-card">' +
          "<h4>Your Progress (Synced to user_store.json)</h4>" +
          '<div class="gsr-sp-seg">' + segHtml + "</div>" +
          '<textarea id="gsrSpNotes" placeholder="Log course links, target completion date, or portfolio repo URL\u2026">' + esc(prog.notes) + "</textarea>" +
        "</div>" +
        '<div class="gsr-sp-card">' +
          "<h4>What Clubs Actually Test in Interviews</h4>" +
          '<ul class="gsr-sp-list">' +
            (pw.clubsTest || []).map((item) => "<li>" + esc(item) + "</li>").join("") +
          "</ul>" +
        "</div>" +
        '<div class="gsr-sp-card">' +
          '<div style="display:flex;align-items:center;justify-content:space-between;gap:8px">' +
            "<h4>1-Weekend Portfolio Brief: " + esc(pw.brief.title) + "</h4>" +
            '<button type="button" class="gsr-sp-btn" id="gsrSpCopyBriefBtn" style="padding:3px 9px;font-size:10.5px">Copy Brief</button>' +
          "</div>" +
          '<div style="font-size:12px;line-height:1.5;color:var(--gsr-text-primary)">' + esc(pw.brief.steps) + "</div>" +
          '<div style="font-size:11px;color:var(--gsr-text-secondary)"><b>Deliverable:</b> ' + esc(pw.brief.deliverable) + "</div>" +
        "</div>" +
        rolesHtml +
        '<div class="gsr-sp-card">' +
          "<h4>Official Docs, Courses &amp; Open Data</h4>" +
          '<div class="gsr-sp-links">' + linksHtml + "</div>" +
        "</div>" +
      "</div>" +
      '<div class="gsr-sp-ftr">' +
        '<div style="display:flex;gap:6px;flex-wrap:wrap">' +
          '<button type="button" class="gsr-sp-btn" id="gsrSpSimVaultBtn">+ Simulate in CV Vault</button>' +
        "</div>" +
        '<button type="button" class="gsr-sp-btn primary" id="gsrSpDoneBtn">Done</button>' +
      "</div>";

    document.getElementById("gsrSpCloseBtn").onclick = close;
    document.getElementById("gsrSpDoneBtn").onclick = close;

    modal.querySelectorAll("[data-sp-status]").forEach((btn) => {
      btn.onclick = () => {
        const st = btn.getAttribute("data-sp-status") || "not_started";
        saveProgressEntry(pw.name, { status: st });
        renderModal();
      };
    });

    const notesEl = document.getElementById("gsrSpNotes");
    if (notesEl) {
      let noteTimer = null;
      notesEl.addEventListener("input", () => {
        if (noteTimer) clearTimeout(noteTimer);
        noteTimer = setTimeout(() => {
          saveProgressEntry(pw.name, { notes: notesEl.value });
        }, 250);
      });
    }

    const copyBtn = document.getElementById("gsrSpCopyBriefBtn");
    if (copyBtn) {
      copyBtn.onclick = () => {
        const txt = pw.name + " -- 1-Weekend Portfolio Brief: " + pw.brief.title + "\n\n" + pw.brief.steps + "\nDeliverable: " + pw.brief.deliverable;
        try {
          if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(txt);
        } catch (_) {}
        copyBtn.textContent = "Copied \u2713";
        setTimeout(() => { copyBtn.textContent = "Copy Brief"; }, 1400);
      };
    }

    const simBtn = document.getElementById("gsrSpSimVaultBtn");
    if (simBtn) {
      simBtn.onclick = () => {
        close();
        if (window.GSRCVVault && typeof window.GSRCVVault.openVault === "function") {
          window.GSRCVVault.openVault("slot_1", true);
        } else {
          const vb = document.getElementById("gsrCvVaultBtn");
          if (vb) vb.click();
        }
      };
    }

    modal.querySelectorAll("[data-sp-jump-rid]").forEach((btn) => {
      btn.onclick = () => {
        const rid = btn.getAttribute("data-sp-jump-rid");
        close();
        const telBd = document.getElementById("gsrTelemetryBackdrop");
        if (telBd) telBd.classList.remove("open");
        if (rid && typeof window.GSR_FOCUS_OPP === "function") window.GSR_FOCUS_OPP(rid);
      };
    });

    bd.classList.add("open");
  }

  function open(skillName, context) {
    const canon = canonicalName(skillName);
    if (!canon) return;
    activeSkill = canon;
    const liveLookup = (window.GSR_SKILL_GAP_LOOKUP && window.GSR_SKILL_GAP_LOOKUP[canon.toLowerCase()]) || null;
    activeContext = Object.assign({}, liveLookup || {}, context || {});
    renderModal();
  }

  function close() {
    activeSkill = null;
    const bd = document.getElementById("gsrSkillPathwayBackdrop");
    if (bd) bd.classList.remove("open");
  }

  function formatProgressBadge(skillName) {
    const p = getProgress(skillName);
    if (p.status === "learning") return '<span class="gsr-sp-prog-pill learning">Learning</span>';
    if (p.status === "portfolio_ready") return '<span class="gsr-sp-prog-pill portfolio_ready">Portfolio Ready</span>';
    return "";
  }

  document.addEventListener("click", (ev) => {
    const el = ev.target && ev.target.closest ? ev.target.closest("[data-pathway-skill]") : null;
    if (!el) return;
    ev.stopPropagation();
    const skill = el.getAttribute("data-pathway-skill");
    const ctx = {};
    const cnt = el.getAttribute("data-pathway-count");
    const pct = el.getAttribute("data-pathway-pct");
    const cat = el.getAttribute("data-pathway-cat");
    if (cnt != null && cnt !== "") ctx.roles_count = Number(cnt);
    if (pct != null && pct !== "") ctx.pct_of_market = Number(pct);
    if (cat) ctx.category = cat;
    open(skill, ctx);
  });

  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && activeSkill) {
      close();
    }
  });

  window.GSRSkillPathways = {
    CATALOG: CATALOG,
    STATUS_OPTIONS: STATUS_OPTIONS,
    canonicalName: canonicalName,
    getPathway: getPathway,
    getProgress: getProgress,
    getProgressMap: getProgressMap,
    saveProgressEntry: saveProgressEntry,
    formatProgressBadge: formatProgressBadge,
    open: open,
    close: close
  };
})();
