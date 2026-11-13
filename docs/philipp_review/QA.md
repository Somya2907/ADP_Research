# Verification record

## Frozen evidence

- Thirty cases, fifteen training and fifteen test; ninety graph JSON files pass schema validation.
- All sixty student graphs reproduce their saved T4 L-GED scores under embedding alignment and combined Rule alignment.
- Every reconstructed top-ten selection matches the saved text actually inserted into that case's prompt. Sources come from training cases.
- Primary test means reproduce 133.63 and 115.17; all fifteen improve. Recovery is a separate measure: 17.8% to 40.2%.
- The audit includes 900 ordered all-case pairs, including 225 test-to-training pairs. Source and artifact hashes are checked.
- A second rebuild succeeded using only the public graph/checklist snapshot, without reading original ignored model outputs.

## Automated and browser checks

- Five targeted tests cover citation variants/unknowns, factual masking, graph and score/provenance integrity, audit completeness, and Streamlit view/case/stage switching.
- Published graphs have valid edge endpoints. Display highlights use stored experimental alignments, not literal node-label matching.
- Local browser checks passed for all four views, actual graph canvases, node detail inspection and teacher/student comparison.
- A fresh unauthenticated browser verified the public app at `https://firaco-research.streamlit.app`, including E2, H7, all four views, and two-panel graph comparison. No JavaScript page errors occurred. Streamlit Cloud's app is inside its `/~/+/` frame; the check targeted that frame rather than only the outer HTML shell.
- Browser verification details are in [browser_verification.json](browser_verification.json).

## Presentation checks

- The PPTX reloads with python-pptx and contains eighteen slides: twelve main slides and six appendix slides. All slides have speaker notes.
- The PDF contains eighteen 16:9 pages. All slides were rendered and inspected for clipping and legibility; the build checks text-box height.
- Both presentation formats use the same layout, content and figure inputs. PowerPoint text and tables are native editable objects. Slides 4–5 embed the approved draw.io architecture as widescreen image exports; their editable draw.io source and editor links are included.
- The embedded picture bytes on slides 4–5 match the draw.io exports exactly. Both pictures link to the corresponding draw.io editor, and both revised PDF pages were visually checked.
- The app address and QR code target the public deployment. The results and question briefs are one PDF page each.
- An A100 result is not included. The A100 stash and unrelated existing working-tree edits are preserved.

## Practical limits

Passing the checks above verifies the research presentation and app, not the legal correctness of the generated references. Citation disagreements are excluded from primary L-GED. The existing-case distance analysis is exploratory and not a new-case robustness experiment. The proposed fresh-case pilot still requires expert review and execution.
