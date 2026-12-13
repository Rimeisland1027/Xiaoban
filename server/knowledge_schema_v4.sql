CREATE TABLE kg_single_review (
    run_id TEXT PRIMARY KEY,
    student_id TEXT NOT NULL REFERENCES kg_student,
    device_id TEXT NOT NULL REFERENCES kg_device,
    qid TEXT NOT NULL,
    started_at INTEGER NOT NULL
) STRICT;
