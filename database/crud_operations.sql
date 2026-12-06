-- CSE 412 Phase 02: ASU Study-Group Finder, revised Part 8B.
-- Use database asu_study_group_finder in pgAdmin.
-- Run one section at a time, in order.
-- Verify each result before continuing; stop if anything differs from expectations.
-- Each INSERT, UPDATE, and DELETE must affect exactly one row.
-- Check pgAdmin Messages and the returned row before continuing.
-- Check the business rules before each write.
-- Ensure no other users or applications change the data during this demonstration.

-- 1A: INSERT before
-- Expect Sam (5) enrolled in MAT 243 (one row).
SELECT s.student_id, s.name, c.course_code
FROM students AS s
JOIN enrollments AS e ON e.student_id = s.student_id
JOIN courses AS c ON c.course_id = e.course_id
WHERE s.student_id = 5 AND c.course_code = 'MAT 243';

-- Expect session 4: Induction and Counting Practice, MAT 243, active,
-- organizer Riley (4), not_started=true, 2 participants, maximum 4, 2 spots.
SELECT ss.session_id, ss.topic, c.course_code, ss.organizer_id,
       ss.status, ss.start_time,
       ss.start_time > (CURRENT_TIMESTAMP AT TIME ZONE 'America/Phoenix') AS not_started,
       ss.max_participants, COUNT(p.student_id) AS participant_count,
       ss.max_participants - COUNT(p.student_id) AS available_spots
FROM study_sessions AS ss
JOIN courses AS c ON c.course_id = ss.course_id
LEFT JOIN participations AS p ON p.session_id = ss.session_id
WHERE ss.session_id = 4
GROUP BY ss.session_id, c.course_code;

-- Expect zero rows: Sam must not already be participating.
SELECT student_id, session_id, join_time
FROM participations
WHERE student_id = 5 AND session_id = 4;

-- 1B: INSERT
-- Run ONLY after every 1A check passes. Expect INSERT 0 1 and Sam's new row.
INSERT INTO participations
    (student_id, session_id, join_time)
VALUES
    (5, 4, CURRENT_TIMESTAMP AT TIME ZONE 'America/Phoenix')
RETURNING *;

-- 1C: INSERT after
-- Expect Riley (4), Maya (2), and Sam (5). Keep Sam's join_time for step 3A.
SELECT p.student_id, s.name, p.session_id, p.join_time
FROM participations AS p
JOIN students AS s ON s.student_id = p.student_id
WHERE p.session_id = 4
ORDER BY p.student_id;

-- Expect participant_count=3.
SELECT COUNT(*) AS participant_count
FROM participations
WHERE session_id = 4;

-- 2A: UPDATE before
-- Expect session 3, UML and Requirements Workshop, organizer_id=7 (Casey).
-- Original description: Compare use cases, class diagrams, and functional
-- requirements for a small application. Keep this row for comparison with 2C.
SELECT *
FROM study_sessions
WHERE session_id = 3;

-- 2B: UPDATE
-- Run after confirming 2A. Expect UPDATE 1 and the updated session row.
UPDATE study_sessions
SET description = 'Review use cases, class diagrams, and functional requirements for the group project.'
WHERE session_id = 3
RETURNING *;

-- 2C: UPDATE after
-- Expect the replacement description; every other session column stays the same.
SELECT *
FROM study_sessions
WHERE session_id = 3;

-- 3A: DELETE before
-- First confirm 1B succeeded and 1C showed exactly three participants.
-- Expect Sam's membership, the same join_time returned by 1B, and
-- is_organizer=false. Stop if Sam is missing, is the organizer, or differs.
SELECT p.student_id, s.name, p.session_id, p.join_time,
       p.student_id = ss.organizer_id AS is_organizer
FROM participations AS p
JOIN students AS s ON s.student_id = p.student_id
JOIN study_sessions AS ss ON ss.session_id = p.session_id
WHERE p.student_id = 5 AND p.session_id = 4;

-- 3B: DELETE
-- Run ONLY after 3A passes. Expect DELETE 1 and Sam's removed membership.
DELETE FROM participations
WHERE student_id = 5
  AND session_id = 4
RETURNING *;

-- 3C: DELETE after
-- Expect only Maya (2) and Riley (4); Sam (5) must be absent.
SELECT p.student_id, s.name, p.session_id, p.join_time
FROM participations AS p
JOIN students AS s ON s.student_id = p.student_id
WHERE p.session_id = 4
ORDER BY p.student_id;

-- Expect participant_count=2, restoring the original membership count.
SELECT COUNT(*) AS participant_count
FROM participations
WHERE session_id = 4;

-- 4: Final record counts
-- Expect 8, 4, 2, 20, 6, 16 respectively: 56 records total.
-- Counts return to baseline; session 3 keeps its updated description.
SELECT 'students' AS table_name, COUNT(*) AS row_count FROM students
UNION ALL SELECT 'courses', COUNT(*) FROM courses
UNION ALL SELECT 'locations', COUNT(*) FROM locations
UNION ALL SELECT 'enrollments', COUNT(*) FROM enrollments
UNION ALL SELECT 'study_sessions', COUNT(*) FROM study_sessions
UNION ALL SELECT 'participations', COUNT(*) FROM participations;
