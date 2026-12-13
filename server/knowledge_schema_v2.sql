CREATE TABLE kg_guardian (
    guardian_id TEXT PRIMARY KEY,
    token_hash TEXT NOT NULL UNIQUE,
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1))
) STRICT;

CREATE TABLE kg_guardian_student (
    guardian_id TEXT NOT NULL REFERENCES kg_guardian,
    student_id TEXT NOT NULL REFERENCES kg_student,
    PRIMARY KEY (guardian_id, student_id)
) STRICT;
CREATE INDEX kg_guardian_student_reverse ON kg_guardian_student(student_id);

CREATE TABLE kg_device (
    device_id TEXT PRIMARY KEY,
    guardian_id TEXT NOT NULL REFERENCES kg_guardian,
    token_hash TEXT NOT NULL UNIQUE,
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1))
) STRICT;

CREATE TABLE kg_device_selection (
    device_id TEXT PRIMARY KEY REFERENCES kg_device,
    selection_id TEXT NOT NULL UNIQUE,
    student_id TEXT NOT NULL REFERENCES kg_student,
    lesson_id TEXT NOT NULL,
    period_no INTEGER NOT NULL CHECK (period_no > 0)
) STRICT;

CREATE UNIQUE INDEX kg_active_formal_device ON kg_review_session(device_id)
WHERE mode = 'formal' AND status = 'active';

CREATE TABLE kg_catalog_release (
    version TEXT PRIMARY KEY REFERENCES kg_mapping_version,
    checksum TEXT NOT NULL
) STRICT;
