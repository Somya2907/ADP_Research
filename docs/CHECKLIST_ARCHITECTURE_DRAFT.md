# How teacher feedback becomes a student checklist

Final diagrams: [preview and draw.io editor links](CHECKLIST_ARCHITECTURE.md) · [PDF](figures/CHECKLIST_ARCHITECTURE.pdf) · [editable file](figures/CHECKLIST_ARCHITECTURE.drawio).

Architecture draft for Prof. Philipp · Current checklist methodology

**Purpose:** Find legal elements the student misses on practice cases, then retrieve those elements as reminders for a new case.

## A. Build the checklist store

**15 training cases** · Teacher: Claude Opus 4.6 · Student: Llama-3.2-3B-Instruct

```mermaid
flowchart TB
    CASES["1. Training cases<br/>Facts and legal question"]
    TEACHER["Teacher LLM<br/>Case + law packet<br/>→ FIRACO graph"]
    STUDENT["Student LLM — baseline<br/>Case<br/>→ FIRACO graph"]
    COMPARE["2. Compare the graphs<br/>Align nodes, identify gaps, calculate L-GED"]
    EXTRACT["3. Extract checklist candidates<br/>Teacher Rules and Obligations<br/>the student missed"]
    GROUP["4. Filter and group candidates<br/>Same node type + normalized statute sections<br/>Count contributing training cases"]
    STORE[("5. Checklist store<br/>Legal statement · citation · jurisdiction<br/>source cases · support")]

    CASES --> TEACHER
    CASES --> STUDENT
    TEACHER --> COMPARE
    STUDENT --> COMPARE
    COMPARE --> EXTRACT --> GROUP --> STORE

    classDef model fill:#EDE9FE,stroke:#7C3AED,color:#251542;
    classDef process fill:#EFF6FF,stroke:#2563EB,color:#172554;
    classDef storage fill:#FEF3C7,stroke:#B45309,color:#451A03;
    class TEACHER,STUDENT model;
    class CASES,COMPARE,EXTRACT,GROUP process;
    class STORE storage;
```

**What is stored:** Teacher wording and its citation, jurisdiction, node type, source case and relevant attributes. Obligation items also retain status and deadline when available. A cluster's **support** is the number of distinct training cases contributing to it.

The candidate filter excludes citations flagged as fabricated by the statute index and labels containing supplied training-party names. Student-only nodes, connection differences and citation disagreements are reported separately; they do not directly create checklist items.

## B. Use the store on a new case

**15 separate test cases** · Retrieve items using the new case's facts and question

```mermaid
flowchart TB
    CASE["New test case<br/>Facts and legal question"]
    STORE[("Checklist store<br/>Built from training cases")]
    RETRIEVE["1. Retrieve up to 10 items<br/>Match jurisdiction<br/>Rank by meaning similarity + training support"]
    FORMAT["2. Format the checklist<br/>Require applicable Rule/Obligation nodes<br/>and an Application to the facts"]
    STUDENT["3. Student LLM<br/>FIRACO instructions + checklist + case<br/>→ new FIRACO graph"]
    EVALUATE["4. Measure the change<br/>Score baseline and checklist graphs<br/>against the same teacher reference"]
    BASELINE["Baseline student graph<br/>Same case, without checklist"]
    REFERENCE["Test teacher reference graph<br/>Teacher received case + law packet"]

    CASE --> RETRIEVE
    STORE --> RETRIEVE
    RETRIEVE --> FORMAT --> STUDENT --> EVALUATE
    CASE --> STUDENT
    BASELINE --> EVALUATE
    REFERENCE --> EVALUATE

    classDef model fill:#EDE9FE,stroke:#7C3AED,color:#251542;
    classDef process fill:#EFF6FF,stroke:#2563EB,color:#172554;
    classDef storage fill:#FEF3C7,stroke:#B45309,color:#451A03;
    class STUDENT model;
    class CASE,RETRIEVE,FORMAT,EVALUATE,BASELINE,REFERENCE process;
    class STORE storage;
```

**The test teacher graph is used for scoring, not for building the store or selecting reminders.** Clustering, ranking and checklist formatting run in code; meaning similarity comes from an embedding model. The student's weights stay fixed.

## One example through the architecture

| Step | Stored example |
| --- | --- |
| Find a gap | On H1, the student missed the teacher Rule requiring a bias audit no more than one year before AEDT use. |
| Group recurring gaps | Related missing Rules from E1, H1, H3 and M6 share the normalized section set `{nyc:20-871, nyc:5-301}`. Their cluster has **support 4**. |
| Choose wording | The cluster displays H1's teacher wording: “Bias audit required no more than one year prior to use of AEDT.” |
| Retrieve for E2 | The cluster is eligible for E2's NYC jurisdiction and is ranked using its meaning similarity to E2 and its training support. |
| Insert the reminder | Code adds a checklist item asking for a Rule node with the stored citation and statement. The checklist header asks for an Application when E2's facts trigger the item. |

Grouping uses node type and normalized section set; it does not establish that every statement in a cluster has identical meaning. For example, H3's item also mentions substantial modification.

## Repeated rounds and settings

For later rounds, apply the checklist to training cases again, re-mine remaining gaps, update retrieval priorities, and optionally select another stored wording for unsuccessful items. These store updates use training results.

- **First-round ranking:** embedding similarity + `0.5 × normalized support`; select up to **10** jurisdiction-eligible clusters.
- **Later-round ranking:** also add `0.25 × training-derived priority`.
- **Measurement:** legal-weighted graph edit distance (L-GED; lower is better) and recovery of teacher Rules/Obligations. Citation disagreements are a separate diagnostic.

Example artifacts: [checklist store](../results/loop/checklist_t4/store_round_1.json) · [E2's inserted checklist](../data/outputs/loop/checklist_t4/round_1/E2_notes.txt).

This draft describes the checklist experiment on `phase5-iterative-loop`, where the baseline student does not receive the full law packet. The A100 experiment that gives laws to both student conditions is a separate variant.
