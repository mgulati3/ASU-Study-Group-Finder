-- ASU Study-Group Finder: CSE 412 Phase 02, Part 3.
-- PostgreSQL 18 schema based on the Phase 01 ER diagram.
-- Foreign keys use PostgreSQL's default NO ACTION behavior.
-- This file contains schema definitions only; it does not reset existing data.

-- Store password hashes only.
CREATE TABLE students (
    student_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR NOT NULL,
    email VARCHAR NOT NULL UNIQUE,
    password VARCHAR NOT NULL
);

CREATE TABLE courses (
    course_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_code VARCHAR NOT NULL UNIQUE,
    course_title VARCHAR NOT NULL
);

CREATE TABLE locations (
    location_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    building VARCHAR NOT NULL,
    room VARCHAR
);

-- Each session has exactly one course, organizer, and location.
-- These foreign keys are not UNIQUE: each referenced entity may have many sessions.
-- available_spots is derived from capacity and current participations, not stored.
CREATE TABLE study_sessions (
    session_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_id INTEGER NOT NULL REFERENCES courses (course_id),
    organizer_id INTEGER NOT NULL REFERENCES students (student_id),
    location_id INTEGER NOT NULL REFERENCES locations (location_id),
    topic VARCHAR NOT NULL,
    description TEXT,
    start_time TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    end_time TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    max_participants INTEGER NOT NULL,
    status VARCHAR NOT NULL DEFAULT 'active',
    CONSTRAINT study_sessions_positive_capacity CHECK (max_participants > 0),
    CONSTRAINT study_sessions_valid_status CHECK (status IN ('active', 'cancelled')),
    CONSTRAINT study_sessions_valid_time_range CHECK (start_time < end_time)
);

-- Enrolls in: many-to-many association between students and courses.
-- The composite key prevents duplicate enrollment in the same course.
CREATE TABLE enrollments (
    student_id INTEGER NOT NULL REFERENCES students (student_id),
    course_id INTEGER NOT NULL REFERENCES courses (course_id),
    PRIMARY KEY (student_id, course_id)
);

-- Joins: many-to-many association between students and study sessions.
-- join_time belongs to the relationship; the composite key prevents duplicate membership.
CREATE TABLE participations (
    student_id INTEGER NOT NULL REFERENCES students (student_id),
    session_id INTEGER NOT NULL REFERENCES study_sessions (session_id),
    join_time TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (student_id, session_id)
);

-- The app enforces these rules:
-- * Organizers and participants are enrolled in the session's course.
-- * The organizer is automatically a participant, counts toward capacity, and cannot leave.
-- * Every session retains at least one participant, as required by total participation.
-- * Concurrent joins and capacity edits cannot exceed max_participants.
-- * Cancelled sessions do not accept new participants.
-- * New sessions start in the future, and only the organizer may edit or cancel them.
