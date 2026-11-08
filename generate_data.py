"""
Generate SYNTHETIC project-delivery data for the Bottleneck Analyzer.

Realistic patterns are built in so the analysis has something real to find:
  * one approver is much slower than the others (approval bottleneck)
  * two developers receive far more tasks than the rest (workload imbalance)
  * larger story points -> longer work, more reopens
  * Critical tasks get picked up faster

Run:  python generate_data.py
Output: data/*.csv  (NULLs written as \\N so MySQL LOAD DATA reads them as NULL)
NOTE: this data is synthetic. Say so in your README.
"""
from pathlib import Path
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
OUT = Path("data")
OUT.mkdir(exist_ok=True)

AS_OF = pd.Timestamp("2025-06-08 18:00")   # "today" inside the dataset
N_TASKS = 1500
SPRINTS_PER_PROJECT = 12
FIRST_SPRINT_START = pd.Timestamp("2025-01-06")

# ---------- projects ----------
projects = pd.DataFrame({
    "project_id": [1, 2, 3, 4, 5],
    "name": ["Payments Portal", "Mobile App", "Inventory System",
             "Analytics Dashboard", "Customer CRM"],
    "start_date": [FIRST_SPRINT_START.date()] * 5,
    "deadline": pd.to_datetime(["2025-06-30", "2025-06-20", "2025-07-15",
                                "2025-06-10", "2025-07-31"]).date,
})

# ---------- people ----------
people = [
    (1, "Anil", "Developer"), (2, "Bhavya", "Developer"),
    (3, "Chandran", "Developer"), (4, "Divya", "Senior Developer"),
    (5, "Eldho", "Developer"), (6, "Fathima", "QA"),
    (7, "Gopal", "Developer"), (8, "Hari", "Developer"),
    (9, "Irfan", "Senior Developer"), (10, "Jisha", "QA"),
    (11, "Kiran", "Developer"), (12, "Lakshmi", "Developer"),
    (13, "Meera", "Tech Lead"), (14, "Nikhil", "Tech Lead"),
    (15, "Omar", "Manager"),
]
developers = pd.DataFrame(people, columns=["dev_id", "name", "role"])
worker_ids = list(range(1, 13))
approver_ids = [13, 14, 15]

# workload imbalance: devs 3 and 7 get ~3x the tasks
load_w = np.array([3.0 if d in (3, 7) else 1.0 for d in worker_ids])
load_p = load_w / load_w.sum()
# per-developer speed (lower = faster)
speed = dict(zip(worker_ids, rng.uniform(0.8, 1.3, len(worker_ids))))
# approval bottleneck: mean wait in days per approver (Omar is slow)
approver_mean_wait = {13: 1.0, 14: 2.0, 15: 5.5}
approver_p = [0.35, 0.30, 0.35]

# ---------- sprints ----------
sprint_rows = []
for p in projects["project_id"]:
    for k in range(SPRINTS_PER_PROJECT):
        start = FIRST_SPRINT_START + pd.Timedelta(days=14 * k)
        sprint_rows.append({
            "sprint_id": (p - 1) * SPRINTS_PER_PROJECT + k + 1,
            "project_id": p,
            "start_date": start.date(),
            "end_date": (start + pd.Timedelta(days=13)).date(),
        })
sprints = pd.DataFrame(sprint_rows)

# ---------- tasks + approvals ----------
priorities = ["Low", "Medium", "High", "Critical"]
prio_p = [0.25, 0.40, 0.25, 0.10]
points_choices = [1, 2, 3, 5, 8, 13]
points_p = [0.15, 0.25, 0.25, 0.20, 0.10, 0.05]
queue_factor = {"Low": 1.4, "Medium": 1.0, "High": 0.7, "Critical": 0.4}


def days(x):
    return pd.Timedelta(days=float(x))


task_rows, approval_rows = [], []
for tid in range(1, N_TASKS + 1):
    sp = sprints.iloc[rng.integers(len(sprints))]
    sprint_start = pd.Timestamp(sp["start_date"])
    due = pd.Timestamp(sp["end_date"])

    assignee = int(rng.choice(worker_ids, p=load_p))
    priority = str(rng.choice(priorities, p=prio_p))
    points = int(rng.choice(points_choices, p=points_p))
    load_factor = 1.0 + 0.12 * (load_w[assignee - 1] - 1)   # overloaded devs slower

    created = sprint_start - days(rng.integers(0, 5)) + days(rng.random())
    started = created + days(rng.exponential(2.2) * queue_factor[priority] * load_factor)
    work = points * 1.15 * rng.lognormal(0, 0.4) * speed[assignee] * load_factor
    work_done = started + days(work)

    approver = int(rng.choice(approver_ids, p=approver_p))
    wait = rng.gamma(2.0, approver_mean_wait[approver] / 2.0)
    approved = work_done + days(wait)

    reopen = int(rng.poisson(0.04 + 0.02 * points))
    completed = approved + days(sum(rng.uniform(1, 3, reopen))) if reopen else approved

    # status as of AS_OF
    row_started, row_completed, status = started, completed, "Done"
    approval = None
    if started > AS_OF:
        row_started, row_completed, status = None, None, "To Do"
    elif work_done > AS_OF:
        row_completed, status = None, "In Progress"
    else:
        if approved > AS_OF:
            approval = (tid, approver, work_done, None)
            row_completed, status = None, "In Review"
        else:
            approval = (tid, approver, work_done, approved)
            if completed > AS_OF:
                row_completed, status = None, "In Review"

    task_rows.append({
        "task_id": tid, "project_id": int(sp["project_id"]),
        "sprint_id": int(sp["sprint_id"]), "assignee_id": assignee,
        "priority": priority, "story_points": points,
        "created_at": created.round("s"),
        "started_at": row_started.round("s") if row_started is not None else None,
        "completed_at": row_completed.round("s") if row_completed is not None else None,
        "due_date": due.date(), "status": status,
        "reopen_count": reopen if status == "Done" else min(reopen, 1),
    })
    if approval:
        approval_rows.append({
            "task_id": approval[0], "approver_id": approval[1],
            "requested_at": approval[2].round("s"),
            "approved_at": approval[3].round("s") if approval[3] is not None else None,
        })

tasks = pd.DataFrame(task_rows)
approvals = pd.DataFrame(approval_rows)

for name, df in [("projects", projects), ("developers", developers),
                 ("sprints", sprints), ("tasks", tasks), ("approvals", approvals)]:
    df.to_csv(OUT / f"{name}.csv", index=False, na_rep="\\N")
    print(f"{name:11s} {len(df):5d} rows")

# quick sanity summary
done = tasks[tasks.status == "Done"].copy()
done["late"] = pd.to_datetime(done.completed_at) > pd.to_datetime(done.due_date) + pd.Timedelta(days=1)
print("\nDone tasks:", len(done), "| late %:", round(done.late.mean() * 100, 1))
print(tasks.status.value_counts().to_string())
