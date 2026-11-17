-- Smoke test for the database schema. Run on a database migrated with Alembic
-- (not on schema_export.sql, which lacks the CHECK / CASCADE rules):
--   cd Backend && alembic upgrade head
--   psql "<DATABASE_URL>" -v ON_ERROR_STOP=1 -f ../docs/design/smoke_test.sql
-- Everything runs inside a transaction that is rolled back at the end.
-- Any unexpected result raises an exception and stops the script.

BEGIN;

-- fixtures 
INSERT INTO users (username, email, password_hash, role) VALUES
  ('CS-051', 'student1@neduet.edu.pk', 'hash', 'Student'),
  ('CS-056', 'student2@neduet.edu.pk', 'hash', 'Student'),
  ('inst1',  'inst1@neduet.edu.pk',    'hash', 'Instructor'),
  ('admin1', 'admin1@neduet.edu.pk',   'hash', 'Admin');

INSERT INTO assignments (instructor_id, title)
  SELECT user_id, 'Assignment 1' FROM users WHERE username = 'inst1';

INSERT INTO model_versions (model_version, trained_by, accuracy, is_active)
  SELECT 'rf_v1.0', user_id, 0.91, TRUE FROM users WHERE username = 'admin1';

INSERT INTO submissions (student_id, assignment_id, filename, file_hash, source_code)
  SELECT u.user_id, a.assignment_id, 'a1.py', repeat('a', 64), 'def f(): pass'
  FROM users u, assignments a WHERE u.username = 'CS-051';

INSERT INTO submissions (student_id, assignment_id, filename, file_hash, source_code)
  SELECT u.user_id, a.assignment_id, 'a1.py', repeat('b', 64), 'def f(): pass'
  FROM users u, assignments a WHERE u.username = 'CS-056';

INSERT INTO functions (submission_id, function_name, start_line, end_line, source_snippet)
  SELECT submission_id, 'f1', 1, 5, 'def f1(): ...' FROM submissions ORDER BY submission_id LIMIT 1;
INSERT INTO functions (submission_id, function_name, start_line, end_line, source_snippet)
  SELECT submission_id, 'f2', 7, 12, 'def f2(): ...' FROM submissions ORDER BY submission_id LIMIT 1;
INSERT INTO functions (submission_id, function_name, start_line, end_line, source_snippet)
  SELECT submission_id, 'g1', 1, 5, 'def g1(): ...' FROM submissions ORDER BY submission_id DESC LIMIT 1;

INSERT INTO feature_vectors (function_id, identifier_avg_length, naming_convention_ratio, comment_density,
    docstring_present, avg_line_length, empty_line_ratio, ast_depth_avg, ast_depth_max,
    branching_factor, nesting_depth_max, decision_points, params_per_function)
  SELECT function_id, 6.5, 1.0, 0.1, TRUE, 32.0, 0.1, 4.2, 7, 1.8, 2, 3, 2 FROM functions;

INSERT INTO classification_verdicts (function_id, model_version, predicted_label, confidence_score)
  SELECT function_id, 'rf_v1.0', 'Human', 0.83 FROM functions;

INSERT INTO similarity_results (submission_id_a, submission_id_b, similarity_score, is_flagged)
  SELECT min(submission_id), max(submission_id), 82.5, TRUE FROM submissions;

INSERT INTO similarity_matched_functions (similarity_id, function_id_a, function_id_b, function_similarity)
  SELECT s.similarity_id,
         (SELECT min(function_id) FROM functions),
         (SELECT max(function_id) FROM functions), 88.0
  FROM similarity_results s;

INSERT INTO review_actions (submission_id, instructor_id, action_type, original_verdict, new_verdict, remark)
  SELECT s.submission_id, u.user_id, 'Override', 'Human', 'AI_Generated', 'Looks generated'
  FROM submissions s, users u WHERE u.username = 'inst1' ORDER BY s.submission_id LIMIT 1;

-- Each block must raise the named error; if it does not, the test fails.
CREATE FUNCTION pg_temp.expect_fail(sql TEXT, label TEXT) RETURNS VOID AS $$
BEGIN
  BEGIN
    EXECUTE sql;
  EXCEPTION WHEN OTHERS THEN
    RAISE NOTICE 'PASS  (rejected) %: %', label, SQLERRM;
    RETURN;
  END;
  RAISE EXCEPTION 'FAIL  (accepted) %', label;
END $$ LANGUAGE plpgsql;

SELECT pg_temp.expect_fail($q$
  INSERT INTO classification_verdicts (function_id, model_version, predicted_label, confidence_score)
  SELECT function_id, 'rf_v1.0', 'Human', 0.5 FROM functions LIMIT 1 $q$, 'one verdict per function');

SELECT pg_temp.expect_fail($q$
  UPDATE classification_verdicts SET confidence_score = 1.5 $q$, 'confidence above 1.0');

SELECT pg_temp.expect_fail($q$
  INSERT INTO submissions (student_id, assignment_id, filename, file_hash, source_code)
  SELECT u.user_id, a.assignment_id, 'dup.py', repeat('a', 64), 'x'
  FROM users u, assignments a WHERE u.username = 'CS-051' $q$, 'duplicate re-upload (SR-08)');

SELECT pg_temp.expect_fail($q$
  INSERT INTO users (username, email, password_hash, role)
  VALUES ('cs-051', 'other@neduet.edu.pk', 'h', 'Student') $q$, 'case-insensitive duplicate username');

SELECT pg_temp.expect_fail($q$
  INSERT INTO users (username, email, password_hash, role)
  VALUES ('x1', 'STUDENT1@neduet.edu.pk', 'h', 'Student') $q$, 'case-insensitive duplicate e-mail');

SELECT pg_temp.expect_fail($q$
  INSERT INTO users (username, email, password_hash, role)
  VALUES ('x2', 'not-an-email', 'h', 'Student') $q$, 'malformed e-mail');

SELECT pg_temp.expect_fail($q$
  INSERT INTO model_versions (model_version, is_active) VALUES ('rf_v2.0', TRUE) $q$, 'second active model');

SELECT pg_temp.expect_fail($q$
  INSERT INTO similarity_results (submission_id_a, submission_id_b, similarity_score)
  SELECT max(submission_id), min(submission_id), 10 FROM submissions $q$, 'pair order a < b');

SELECT pg_temp.expect_fail($q$
  INSERT INTO review_actions (submission_id, instructor_id, action_type, original_verdict, new_verdict, remark)
  SELECT s.submission_id, u.user_id, 'Override', 'Human', NULL, 'r'
  FROM submissions s, users u WHERE u.username = 'inst1' LIMIT 1 $q$, 'override without new verdict');

SELECT pg_temp.expect_fail($q$
  INSERT INTO review_actions (submission_id, instructor_id, action_type, original_verdict, remark)
  SELECT s.submission_id, u.user_id, 'Escalate', 'Human', '   '
  FROM submissions s, users u WHERE u.username = 'inst1' LIMIT 1 $q$, 'blank remark');

SELECT pg_temp.expect_fail($q$
  INSERT INTO functions (submission_id, function_name, start_line, end_line, source_snippet)
  SELECT submission_id, 'bad', 10, 5, 'x' FROM submissions LIMIT 1 $q$, 'end_line before start_line');

SELECT pg_temp.expect_fail($q$
  UPDATE submissions SET aggregate_verdict = 'Human' WHERE status = 'Pending' $q$, 'verdict on a Pending submission');

SELECT pg_temp.expect_fail($q$
  INSERT INTO system_config (config_key, config_value) VALUES ('TYPO_KEY', '1') $q$, 'unknown config key');

SELECT pg_temp.expect_fail($q$
  DELETE FROM users WHERE username = 'inst1' $q$, 'deleting a user with dependants (RESTRICT)');

-- cascade: deleting a submission removes all dependants (SR-31)
DO $$
DECLARE sid INTEGER; n INTEGER;
BEGIN
  SELECT min(submission_id) INTO sid FROM submissions;
  DELETE FROM submissions WHERE submission_id = sid;
  SELECT count(*) INTO n FROM functions WHERE submission_id = sid;
  IF n <> 0 THEN RAISE EXCEPTION 'FAIL cascade: functions remain'; END IF;
  SELECT count(*) INTO n FROM similarity_results;
  IF n <> 0 THEN RAISE EXCEPTION 'FAIL cascade: similarity_results remain'; END IF;
  SELECT count(*) INTO n FROM similarity_matched_functions;
  IF n <> 0 THEN RAISE EXCEPTION 'FAIL cascade: matched functions remain'; END IF;
  SELECT count(*) INTO n FROM review_actions;
  IF n <> 0 THEN RAISE EXCEPTION 'FAIL cascade: review_actions remain'; END IF;
  SELECT count(*) INTO n FROM feature_vectors fv
    WHERE NOT EXISTS (SELECT 1 FROM functions f WHERE f.function_id = fv.function_id);
  IF n <> 0 THEN RAISE EXCEPTION 'FAIL cascade: orphan feature vectors'; END IF;
  RAISE NOTICE 'PASS  cascade delete removed all dependants';
END $$;

DO $$
BEGIN
  IF (SELECT count(*) FROM system_config) <> 3 THEN
    RAISE EXCEPTION 'FAIL seed config rows missing';
  END IF;
  RAISE NOTICE 'PASS  seed config present';
END $$;

ROLLBACK;
