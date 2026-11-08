-- Software Project Delivery & Bottleneck Analyzer: MySQL schema
CREATE DATABASE IF NOT EXISTS delivery_analyzer;
USE delivery_analyzer;

DROP TABLE IF EXISTS approvals;
DROP TABLE IF EXISTS tasks;
DROP TABLE IF EXISTS sprints;
DROP TABLE IF EXISTS developers;
DROP TABLE IF EXISTS projects;

CREATE TABLE projects (
    project_id   INT PRIMARY KEY,
    name         VARCHAR(100) NOT NULL,
    start_date   DATE NOT NULL,
    deadline     DATE NOT NULL
);

CREATE TABLE developers (
    dev_id   INT PRIMARY KEY,
    name     VARCHAR(100) NOT NULL,
    role     VARCHAR(50)  NOT NULL      -- Developer, Senior Developer, QA, Tech Lead, Manager
);

CREATE TABLE sprints (
    sprint_id   INT PRIMARY KEY,
    project_id  INT NOT NULL,
    start_date  DATE NOT NULL,
    end_date    DATE NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects(project_id)
);

CREATE TABLE tasks (
    task_id       INT PRIMARY KEY,
    project_id    INT NOT NULL,
    sprint_id     INT NOT NULL,
    assignee_id   INT NOT NULL,
    priority      VARCHAR(10) NOT NULL,  -- Low, Medium, High, Critical
    story_points  INT NOT NULL,
    created_at    DATETIME NOT NULL,
    started_at    DATETIME NULL,
    completed_at  DATETIME NULL,
    due_date      DATE NOT NULL,
    status        VARCHAR(20) NOT NULL,  -- To Do, In Progress, In Review, Done
    reopen_count  INT NOT NULL DEFAULT 0,
    FOREIGN KEY (project_id)  REFERENCES projects(project_id),
    FOREIGN KEY (sprint_id)   REFERENCES sprints(sprint_id),
    FOREIGN KEY (assignee_id) REFERENCES developers(dev_id)
);

CREATE TABLE approvals (
    task_id       INT NOT NULL,
    approver_id   INT NOT NULL,
    requested_at  DATETIME NOT NULL,
    approved_at   DATETIME NULL,          -- NULL = still pending
    PRIMARY KEY (task_id),
    FOREIGN KEY (task_id)     REFERENCES tasks(task_id),
    FOREIGN KEY (approver_id) REFERENCES developers(dev_id)
);

CREATE INDEX idx_tasks_assignee ON tasks(assignee_id);
CREATE INDEX idx_tasks_status   ON tasks(status);
CREATE INDEX idx_approvals_appr ON approvals(approver_id);
