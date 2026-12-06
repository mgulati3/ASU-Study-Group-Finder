-- ASU Study-Group Finder: CSE 412 Phase 02, Part 7A.
-- Three read-only SELECT queries. No passwords are selected.
-- available_spots and other display labels are calculated, never stored.

-- Query 1: Browse all study sessions, including cancelled sessions.
SELECT
    ss.session_id,
    c.course_code,
    c.course_title,
    ss.topic,
    organizer.name AS organizer_name,
    l.building,
    ss.start_time,
    ss.end_time,
    ss.status
FROM study_sessions AS ss
JOIN courses AS c ON c.course_id = ss.course_id
JOIN students AS organizer ON organizer.student_id = ss.organizer_id
JOIN locations AS l ON l.location_id = ss.location_id
ORDER BY ss.start_time, ss.session_id;

-- Query 2: Summarize session capacity and joining availability.
-- LEFT JOIN retains sessions even if they have no participation rows.
-- Count student IDs so empty sessions show zero participants.
-- Cancellation takes priority over capacity; started sessions are also closed.
-- Compare start times in Arizona local time.
SELECT
    ss.session_id,
    c.course_code,
    ss.topic,
    ss.max_participants,
    COUNT(p.student_id) AS participant_count,
    ss.max_participants - COUNT(p.student_id) AS available_spots,
    ss.status,
    CASE
        WHEN ss.status = 'cancelled' THEN 'cancelled'
        WHEN ss.start_time <= (CURRENT_TIMESTAMP AT TIME ZONE 'America/Phoenix')
            THEN 'started - closed to joining'
        WHEN COUNT(p.student_id) >= ss.max_participants THEN 'full'
        ELSE 'available'
    END AS joining_availability
FROM study_sessions AS ss
JOIN courses AS c ON c.course_id = ss.course_id
LEFT JOIN participations AS p ON p.session_id = ss.session_id
GROUP BY ss.session_id, c.course_code
ORDER BY ss.start_time, ss.session_id;

-- Query 3: Show courses enrolled by Avery Chen
SELECT
    s.name AS student_name,
    c.course_code,
    c.course_title
FROM students AS s
JOIN enrollments AS e
    ON s.student_id = e.student_id
JOIN courses AS c
    ON e.course_id = c.course_id
WHERE s.email = 'cse412.demo.student01@asu.edu' ORDER BY c.course_code;
