CREATE TABLE kg_review_cursor (
    session_id TEXT PRIMARY KEY REFERENCES kg_review_session,
    queue_json TEXT NOT NULL,
    position INTEGER NOT NULL CHECK (position >= 0),
    retried INTEGER NOT NULL CHECK (retried IN (0,1)),
    turn_id TEXT NOT NULL UNIQUE
) STRICT;

CREATE TABLE kg_review_receipt (
    attempt_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES kg_review_session,
    qid TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    response_json TEXT NOT NULL
) STRICT;
CREATE INDEX kg_receipt_session ON kg_review_receipt(session_id);

CREATE TABLE kg_review_screen (
    session_id TEXT PRIMARY KEY REFERENCES kg_review_session,
    rev INTEGER NOT NULL,
    card_path TEXT NOT NULL
) STRICT;
