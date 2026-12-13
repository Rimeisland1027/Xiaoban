CREATE TABLE kg_student (
    student_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    grade TEXT,
    created_at INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1))
) STRICT;

CREATE TABLE kg_point (
    kp_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    subject TEXT NOT NULL CHECK (subject IN ('chinese','math','english')),
    category TEXT NOT NULL,
    kind TEXT NOT NULL,
    summary TEXT NOT NULL CHECK (length(trim(summary)) > 0),
    curriculum_ref TEXT,
    revision INTEGER NOT NULL DEFAULT 1 CHECK (revision > 0),
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1))
) STRICT;
CREATE INDEX kg_point_filter ON kg_point(subject, kind, category);

CREATE TABLE kg_edge (
    source TEXT NOT NULL REFERENCES kg_point,
    target TEXT NOT NULL REFERENCES kg_point,
    relation TEXT NOT NULL CHECK (relation IN ('prerequisite','related','part_of')),
    PRIMARY KEY (source, target, relation),
    CHECK (source <> target AND (relation <> 'related' OR source < target))
) STRICT;
CREATE INDEX kg_edge_target ON kg_edge(target);
CREATE TRIGGER kg_edge_acyclic BEFORE INSERT ON kg_edge
WHEN NEW.relation IN ('prerequisite','part_of')
BEGIN
    SELECT RAISE(ABORT, 'cycle in directed knowledge relation')
    WHERE NEW.source IN (
        WITH RECURSIVE reachable(node) AS (
            SELECT NEW.target
            UNION
            SELECT edge.target FROM kg_edge AS edge
            JOIN reachable ON edge.source = reachable.node
            WHERE edge.relation = NEW.relation
        )
        SELECT node FROM reachable
    );
END;
CREATE TRIGGER kg_edge_no_update BEFORE UPDATE ON kg_edge
BEGIN
    SELECT RAISE(ABORT, 'replace an edge by deleting and inserting in one transaction');
END;

CREATE TABLE kg_mapping_version (version TEXT PRIMARY KEY) STRICT;
CREATE TABLE kg_mapping (
    version TEXT NOT NULL REFERENCES kg_mapping_version,
    qid TEXT NOT NULL,
    kp_id TEXT NOT NULL REFERENCES kg_point,
    weight_bp INTEGER NOT NULL CHECK (weight_bp BETWEEN 1 AND 10000),
    PRIMARY KEY (version, qid, kp_id),
    UNIQUE (version, qid, kp_id, weight_bp)
) STRICT;
CREATE INDEX kg_mapping_point ON kg_mapping(kp_id);

CREATE TABLE kg_review_session (
    session_id TEXT PRIMARY KEY,
    student_id TEXT NOT NULL REFERENCES kg_student,
    device_id TEXT NOT NULL,
    lesson_id TEXT NOT NULL,
    period_no INTEGER NOT NULL CHECK (period_no > 0),
    mode TEXT NOT NULL CHECK (mode IN ('formal','debug')),
    started_at INTEGER NOT NULL,
    ended_at INTEGER CHECK (ended_at >= started_at),
    status TEXT NOT NULL CHECK (status IN ('active','completed','cancelled')),
    CHECK ((status = 'active') = (ended_at IS NULL)),
    UNIQUE (session_id, student_id, mode)
) STRICT;
CREATE TRIGGER kg_session_identity BEFORE UPDATE OF
    session_id, student_id, device_id, lesson_id, period_no, mode, started_at ON kg_review_session
BEGIN
    SELECT RAISE(ABORT, 'session binding is immutable');
END;

CREATE TABLE kg_review_record (
    attempt_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    student_id TEXT NOT NULL,
    mode TEXT NOT NULL DEFAULT 'formal' CHECK (mode = 'formal'),
    qid TEXT NOT NULL,
    result TEXT NOT NULL CHECK (result IN ('correct','incorrect')),
    occurred_at INTEGER NOT NULL,
    recorded_at INTEGER NOT NULL,
    mapping_version TEXT REFERENCES kg_mapping_version,
    scoring_version TEXT NOT NULL,
    FOREIGN KEY (session_id, student_id, mode) REFERENCES kg_review_session(session_id, student_id, mode),
    UNIQUE (attempt_id, qid, mapping_version)
) STRICT;
CREATE INDEX kg_record_student_time ON kg_review_record(student_id, occurred_at);
CREATE INDEX kg_record_session ON kg_review_record(session_id);

CREATE TABLE kg_review_event (
    attempt_id TEXT NOT NULL,
    qid TEXT NOT NULL,
    mapping_version TEXT NOT NULL,
    kp_id TEXT NOT NULL,
    weight_bp INTEGER NOT NULL,
    score_before INTEGER NOT NULL CHECK (score_before BETWEEN 0 AND 1000000),
    score_after INTEGER NOT NULL CHECK (score_after BETWEEN 0 AND 1000000),
    PRIMARY KEY (attempt_id, kp_id),
    FOREIGN KEY (attempt_id, qid, mapping_version) REFERENCES kg_review_record(attempt_id, qid, mapping_version),
    FOREIGN KEY (mapping_version, qid, kp_id, weight_bp) REFERENCES kg_mapping(version, qid, kp_id, weight_bp)
) STRICT;
CREATE TABLE kg_user_knowledge (
    student_id TEXT NOT NULL REFERENCES kg_student,
    kp_id TEXT NOT NULL REFERENCES kg_point,
    mastery_score INTEGER NOT NULL CHECK (mastery_score BETWEEN 0 AND 1000000),
    attempt_count INTEGER NOT NULL CHECK (attempt_count > 0),
    correct_count INTEGER NOT NULL CHECK (correct_count BETWEEN 0 AND attempt_count),
    first_seen_at INTEGER NOT NULL,
    last_reviewed_at INTEGER NOT NULL CHECK (last_reviewed_at >= first_seen_at),
    last_correct_at INTEGER CHECK (last_correct_at BETWEEN first_seen_at AND last_reviewed_at),
    scoring_version TEXT NOT NULL,
    CHECK ((correct_count = 0) = (last_correct_at IS NULL)),
    PRIMARY KEY (student_id, kp_id)
) STRICT;
CREATE INDEX kg_state_recent ON kg_user_knowledge(student_id, last_reviewed_at);
