1. The Challenge
Business problem. An investor, a job-seeker or a company’s strategy office wants to compare listed Indian IT services firms on what they actually disclose — revenue and margin trends, headcount and attrition, client and geographic mix, AI investments, and stated risks. Annual reports run to 200–400 pages each, so comparison is slow, inconsistent across readers and easily contaminated by press hearsay. The business problem is a fast, like-for-like comparison in which every statement can be traced to a page of a report.
Technology problem. Ingest three or more annual-report PDFs, extract comparable facts and tables, present at least one comparison chart, and answer natural-language questions grounded solely in the three or more annual reports — with a page or section citation for every answer and an explicit ‘not found in the reports’ response when the evidence is absent. Retrieval quality, citation accuracy and refusal behaviour matter more than UI polish.
2. Common Context
•	Venue / date: NIT Kurukshetra; 30-Nov-2026: 12 pm – 6:30 pm build, 7:00 – 9:00 pm demo and review.
•	Participation: Teams of final-year engineering students in a hackathon.
3. Your Task
Both requirements below must work end to end before anything else is added. How you meet them is your design choice.
#	Requirement	What a good solution shows
R1	Show at least one comparison chart	A chart comparing the three companies on a metric from the reports (revenue, operating margin, headcount, attrition, revenue by geography or vertical). Values carry the report page they came from; units and fiscal years match or the mismatch is stated.
R2	Respond to questions solely based on the Annual Reports	A question box returning an answer plus citations (company, report, page). Questions not answerable from the reports return ‘not found’ instead of a guess. Demonstrate three answerable and two unanswerable questions.

4. Working with Evidence and Assumptions
Data and sources. Download reports from the companies’ investor-relations pages or the exchange portals; prefer the full annual report over a summary. Record title, fiscal year, URL and download date in a source register in your README. Expect large PDFs with multi-column layouts and tables — check early that text extraction works on your three files.
Source	What it is	Credibility
Company investor-relations pages	Official annual-report PDFs.	High (primary)
NSE (nseindia.com) and BSE (bseindia.com) filings	Exchange-filed annual reports and announcements; use when an IR page is slow or ambiguous.	High (primary)

Assumptions
1.	The chosen reports are machine-readable PDFs, not scans. If not: OCR eats iteration 1 — choose different companies instead.
2.	The three reports cover the same fiscal year (or optionally a multi-year identical fiscal period) under Ind AS, so headline numbers are comparable. If not: the chart must state the mismatch or normalize for it.
3.	An LLM with a context window large enough for chunked retrieval is available. If not: R2 can still be met with keyword search plus extractive answers and citations.
4.	Choosing HCLTech as one of the three carries no advantage or penalty.

5. Shared Boundaries
Assumed scope
In scope: three NSE-listed IT companies of the team’s choice; the latest annual report of each and optionally annual reports of earlier years; any extraction, retrieval or LLM approach.
Out of scope: share-price prediction; data from news, broker notes or websites beyond the report itself; investment advice.

•	Open-source libraries are fine; copying a whole project without credit is not.
•	No code sharing between teams.
6. Technology Options for the Implemented Solution
Any extraction, retrieval or LLM approach is in scope; Assumption 3 (Section 4) covers LLM availability and its fallback.
AI in the Solution
AI coding assistants are allowed and encouraged — disclose how you used and verified them.
7. GitHub Repository and Continuous Submission
Repository requirements
•	Git repository with a README containing the run steps, the record of failed attempts, and three sentences on the key contributions of each team member.
•	REPORT.md, included in the final Git commit by 4:00 pm: a 300-word description covering (1) summary of the approach; (2) tools, models and key libraries; (3) constraints; (4) assumptions; (5) top 5 design decisions; (6) AI-assistant support used; (7) prior work referred to; (8) failed attempts.
Required submission checkpoints
•	Each of the three ~90-minute iterations ends in a working, tested increment and a commit.
•	Code freeze: final Git commit by 6:30 pm.
8. Hackathon Stages and Deliverables
Part	Time	What happens
1. Design	12:00 –1:30pm	~30 min data collection; ~60 min ideation, discussion and scoping. Agree what must work by 11 am. Break 11:00 – 11:30: set up repo, environment, keys.
2. Implement	2:00 – 6:30 pm	Three iterations of ~90 min (checkpoints in Section 7). Track every failed attempt. Code freeze at 4:00 pm.
3. Demo & Review	7:00 – 9:00 pm	Demo and Q&A; submit the deliverables (Section 7).

9. Presentation
Judges will ask their own questions of your system, including one not answerable from the reports. A brief 15-minute Technical Interview may follow the demo.
10. How Your Work Will Be Assessed
Judges score the working increment at code freeze, the correctness and traceability of the chart, citation accuracy, honest refusals, and the 300-word description. Each member is asked individually about the part they built.
Grounded and simple beats elaborate and ungrounded.

11. Final Reminder
Ambiguities are intentional: assume, note, go.
