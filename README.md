# Myndrex AI — ERP Software Engineer Assessment

Private working repository for **Prabudeva Udayasooriyan**'s assessment for the **ERP Software Engineer** role at **Myndrex Artificial Intelligence Developing Services** (myndrex.ai, Dubai).

## Mission brief
| | |
|---|---|
| Company | Myndrex Artificial Intelligence Developing Services — myndrex.ai, Dubai. AI & ERP solutions company founded and built in the UAE; founder/CEO Mohammad Jamal Alfalasi |
| Role | ERP Software Engineer (applied on Indeed, 14 Dec 2026). Posted pay AED 4,000/month, Dubai, full-time, immediate start |
| Trigger | Myndrex called on Thu 17 Dec 2026 (~4:14 PM Dubai) |
| Assessment window | **18 hours** from the call, so roughly until **Fri 18 Dec 2026, 10:00 AM Dubai** |
| Presentation | **Fri 18 Dec 2026, 10:00 AM Dubai**, in person at the Myndrex office, bring the output and present it well |
| Tools | **Any tool allowed** ("use any tool needed, up to you") |
| Office address | Not known yet — take it from the assessment message or ask Myndrex |
| Assessment brief | **Not received yet** as of Thu 17 Dec 2026, ~4:20 PM Dubai. Paste it into [`ASSESSMENT_BRIEF.md`](ASSESSMENT_BRIEF.md) when it arrives |

> ⚠️ **Calendar clash:** the **AZ-104 exam is booked Fri 18 Dec 2026, 10:30 AM – 12:30 PM Dubai** at Medical Solidarity, Dubai Knowledge Park. The Myndrex presentation starts at 10:00 AM the same day. Decide early: confirm with Myndrex how long the presentation will take, and whether the visit or the exam can move. Plan travel between the office and Knowledge Park.

## Files
| File | Purpose |
|---|---|
| [`START_PROMPT.md`](START_PROMPT.md) | Ready-to-copy prompt to start in any AI tool (ChatGPT, Claude, Gemini, Cursor, ...) |
| [`ASSESSMENT_BRIEF.md`](ASSESSMENT_BRIEF.md) | Drop-in place for the exact assessment text once received, plus an extraction checklist |
| [`KNOWLEDGE_BASE.md`](KNOWLEDGE_BASE.md) | Prabudeva's profile, ERP/AI strengths, projects, talking points |
| [`docs/JOB_AND_COMPANY.md`](docs/JOB_AND_COMPANY.md) | Job description context and Myndrex company brief with sources |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Architecture notes (fill in while building) |
| [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md) | Step-by-step live demo script |
| [`presentation/PRESENTATION_OUTLINE.md`](presentation/PRESENTATION_OUTLINE.md) | Slide-by-slide outline and talking points |
| `src/` | Application code |
| `presentation/` | Slides (PPTX/PDF/Markdown) |

## 18-hour execution timeline (Dubai time)
| Time | Phase | Output |
|---|---|---|
| Thu 17 Dec, 4:30 – 6:00 PM | Get the brief; read it fully; list requirements and evaluation criteria in `ASSESSMENT_BRIEF.md` | Requirements list |
| 6:00 – 7:30 PM | Design: architecture, data model, agent flow, approval and citation design, demo story | `docs/ARCHITECTURE.md` |
| 7:30 PM – 12:30 AM | Build the core: ERP data model + API + UI slice, synthetic data | Working core |
| 12:30 – 1:00 AM | Short break | |
| Fri 18 Dec, 1:00 – 4:30 AM | Build the AI layer: retrieval with citations, agent tools, approval gate, refusal when rule is silent, audit trail | Working agent |
| 4:30 – 6:00 AM | Tests and evaluations, fix failures, record numbers | Test/eval results |
| 6:00 – 7:00 AM | Documentation: README run steps, architecture, decisions, limitations | Docs done |
| 7:00 – 8:00 AM | Slides and demo script | `presentation/` |
| 8:00 – 8:45 AM | Rehearse the demo and talk twice; prepare offline fallback (recorded video/screenshots) | Confident run |
| 8:45 – 9:15 AM | Final push to GitHub, package output (laptop + USB/PDF backup) | Submission ready |
| 9:15 AM | Leave for the office with buffer | |
| **10:00 AM** | **Present at Myndrex office** | |

If the brief arrives late, compress proportionally but **never skip the demo rehearsal or the fallback**.

## Deliverables checklist
- [ ] Assessment brief pasted into `ASSESSMENT_BRIEF.md`, every requirement mapped to a feature
- [ ] Working application that runs with one command (documented)
- [ ] Synthetic demo data (no real personal data)
- [ ] AI feature as required (agent / retrieval with citations / approvals)
- [ ] Human approval step and audit trail (if relevant to the brief)
- [ ] Tests and/or evaluations, with results written down
- [ ] `README.md` run instructions + `docs/ARCHITECTURE.md`
- [ ] Slides in `presentation/` and demo script in `docs/DEMO_SCRIPT.md`
- [ ] Offline backup of the demo (screen recording or screenshots)
- [ ] Pushed to GitHub `main`; repo link ready to share if asked
- [ ] Office address confirmed; clash with AZ-104 (10:30 AM) decided

## Presentation outline (Fri 18 Dec, 10:00 AM)
1. **Problem** — restate the brief in one sentence; who does this work today and what it costs them.
2. **Approach and architecture** — ERP data model, API, AI/agent flow, citations, approval gate, audit trail; why these choices; tools used.
3. **Live demo** — the happy path end to end, then one exception (missing data / rule silent -> routed to a person), then the audit trail. Keep it to 5–7 minutes.
4. **Business impact** — results in Myndrex's own four numbers: time per case, errors caught, items cleared, hours returned (measured on synthetic data, say so).
5. **Quality and next steps** — tests/evaluations, limitations, what you would add with more time.
6. **Q&A** — be ready on design trade-offs, security and data residency, how you used AI tools, and how this maps to YUMEE and your ERP experience.

Full slide outline: [`presentation/PRESENTATION_OUTLINE.md`](presentation/PRESENTATION_OUTLINE.md).

## Quick start
```bash
git clone https://github.com/prabud0401/myndrex-ai-assessment.git
cd myndrex-ai-assessment
```
Then open `START_PROMPT.md`, copy the prompt into your AI tool, and paste the assessment brief when asked.
