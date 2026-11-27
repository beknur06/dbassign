-- CSCI 341 Assignment 3 - seed data (fictional). Run after schema.sql.

INSERT INTO app_user (user_id, given_name, surname, email, affiliation, country, phone_number) VALUES
 (1,  'Arman',   'Armanov',   'arman.armanov@example.com',   'Nazarbayev University', 'Kazakhstan', '+77010000001'), -- author + reviewer
 (2,  'Amina',   'Aminova',   'amina.aminova@example.com',   'Nazarbayev University', 'Kazakhstan', '+77010000002'), -- author only
 (3,  'Dana',    'Bekova',    'dana.bekova@example.com',     'KBTU',                  'Kazakhstan', '+77010000003'), -- reviewer only
 (4,  'Yerlan',  'Sadykov',   'yerlan.sadykov@example.com',  'ENU',                   'Kazakhstan', '+77010000004'), -- reviewer only
 (5,  'Aigerim', 'Nurlanova', 'aigerim.nurlanova@example.com','SDU',                  'Kazakhstan', '+77010000005'), -- author + reviewer
 (6,  'Timur',   'Kassymov',  'timur.kassymov@example.com',  'AITU',                  'Kazakhstan', '+77010000006'), -- author only
 (7,  'Sara',    'Lee',       'sara.lee@example.com',        'KAIST',                 'South Korea','+82100000007'), -- reviewer only, no reviews
 (8,  'John',    'Smith',     'john.smith@example.com',      'TU Berlin',             'Germany',    '+49300000008'), -- author + reviewer
 (9,  'Maria',   'Garcia',    'maria.garcia@example.com',    'UPM',                   'Spain',      '+34910000009'), -- author only
 (10, 'Ivan',    'Petrov',    'ivan.petrov@example.com',     'ITMO',                  'Russia',     '+78120000010'), -- reviewer only
 (11, 'Li',      'Wei',       'li.wei@example.com',          'Tsinghua University',   'China',      '+86100000011'), -- author only
 (12, 'Ali',     'Khan',      'ali.khan@example.com',        'LUMS',                  'Pakistan',   '+92420000012'); -- reviewer only

INSERT INTO author (author_id, orcid) VALUES
 (1, '0000-0001-0000-0001'), (2, '0000-0001-0000-0002'), (5, NULL),
 (6, '0000-0001-0000-0006'), (8, NULL), (9, '0000-0001-0000-0009'), (11, NULL);

INSERT INTO author_research_area (author_id, area_label) VALUES
 (1, 'Databases'), (1, 'Machine Learning'), (2, 'Information Retrieval'),
 (5, 'Machine Learning'), (6, 'Databases'), (8, 'Natural Language Processing'),
 (8, 'Machine Learning'), (9, 'Distributed Systems'), (11, 'Databases');

INSERT INTO reviewer (reviewer_id, years_experience) VALUES
 (1, 4), (3, 8), (4, 5), (5, 3), (7, 2), (8, 10), (10, 6), (12, 1);

INSERT INTO reviewer_expertise (reviewer_id, area_label) VALUES
 (1, 'Databases'), (3, 'Databases'), (3, 'Data Mining'), (3, 'Machine Learning'),
 (4, 'Databases'), (5, 'Machine Learning'), (7, 'Databases'), (8, 'Natural Language Processing'),
 (8, 'Databases'), (10, 'Machine Learning'), (12, 'Distributed Systems');

INSERT INTO conference (conference_id, name, acronym, description, city, country,
                        start_date, end_date, submission_deadline, review_deadline) VALUES
 (1, 'Astana Database Conference 2026',            'ADBC 2026', 'Data management and ML systems.',     'Astana', 'Kazakhstan', '2026-06-10', '2026-06-12', '2026-02-01', '2026-04-01'),
 (2, 'European Data and Systems Symposium 2026',   'EDSS 2026', 'Databases and AI applications.',      'Berlin', 'Germany',    '2026-07-15', '2026-07-17', '2026-03-01', '2026-05-01'),
 (3, 'Central Asian Information Systems 2027',     'CAIS 2027', 'Newly announced, no submissions yet.', 'Almaty', 'Kazakhstan', '2027-05-20', '2027-05-21', '2027-01-15', '2027-03-15');

INSERT INTO conference_host (conference_id, host_name) VALUES
 (1, 'Nazarbayev University'), (1, 'Astana IT University'),
 (2, 'TU Berlin'), (3, 'KBTU');

-- Reviewer pools
INSERT INTO conference_reviewer (conference_id, reviewer_id) VALUES
 (1, 1), (1, 3), (1, 4), (1, 5), (1, 7), (1, 10),
 (2, 3), (2, 4), (2, 8), (2, 10), (2, 12),
 (3, 5), (3, 12);

INSERT INTO track (track_id, conference_id, name, description, research_area, coordinator_id) VALUES
 (1, 1, 'Data Management',     'Storage, indexing, query processing.', 'Databases',           3),
 (2, 1, 'Machine Learning',    'ML for and with data systems.',        'Machine Learning',    4),
 (3, 1, 'Theory',              'Database theory (no papers yet).',     'Theory',              5),  -- empty track
 (4, 2, 'Database Systems',    'Transactions, cloud databases.',       'Databases',           8),
 (5, 2, 'AI Applications',     'Applied AI and NLP.',                  'Machine Learning',   10),
 (6, 3, 'Distributed Systems', 'Distributed computing.',               'Distributed Systems',12);  -- empty track

INSERT INTO conference_session (session_id, conference_id, title, session_date, start_time, end_time, room_label, chair_id) VALUES
 (1, 1, 'Data Systems I',          '2026-06-10', '10:00', '12:00', 'A101',   3),
 (2, 1, 'Poster Session (Astana)', '2026-06-11', '14:00', '15:30', 'B202',   4),  -- empty, Astana -> deleted in 4.2
 (3, 2, 'Databases and AI',        '2026-07-15', '09:00', '10:30', 'Hall 1', 8),
 (4, 2, 'Late-breaking (Berlin)',  '2026-07-16', '16:00', '17:00', 'Hall 2', 12); -- empty, not Astana -> kept

INSERT INTO paper (paper_id, track_id, title, abstract, submission_date, status, session_id) VALUES
 (1,  1, 'Learned Indexes for Analytical Workloads',
         'We apply Machine Learning models to replace B-tree indexes in column stores.', '2026-01-20', 'accepted', 1),
 (2,  2, 'Cardinality Estimation with Deep Models',
         'A deep machine learning approach to cardinality estimation.',                 '2026-01-25', 'accepted', NULL),
 (3,  1, 'Efficient Join Processing on SSDs',
         'Join algorithms tuned for flash storage.',                                    '2026-01-28', 'rejected', NULL),
 (4,  2, 'Federated Learning at the Edge',
         'Privacy-preserving training across edge devices.',                            '2026-01-30', 'under review', NULL),
 (5,  1, 'Keyword Search over Relational Data',
         'Ranking tuples for keyword queries.',                                         '2026-01-15', 'withdrawn', NULL),
 (6,  2, 'Retrieval-Augmented Question Answering',
         'Combining retrieval with language models.',                                   '2026-01-18', 'withdrawn', NULL),
 (7,  4, 'Transaction Processing in Cloud Databases',
         'Serializable transactions in disaggregated storage.',                         '2026-02-20', 'accepted', 3),
 (8,  4, 'Query Rewriting with Materialized Views',
         'Rule-based rewriting using materialized views.',                              '2026-02-22', 'submitted', NULL),
 (9,  5, 'Neural Machine Translation for Kazakh',
         'Low-resource translation with transformers.',                                 '2026-02-25', 'rejected', NULL),
 (10, 5, 'Graph Neural Networks for Fraud Detection',
         'GNNs over transaction graphs, a MACHINE LEARNING case study.',                '2026-02-26', 'accepted', 3),
 (11, 4, 'Compression of Time-Series Indexes',
         'Space-efficient indexing of sensor data.',                                    '2026-02-27', 'accepted', NULL),
 (12, 4, 'Replication Protocols Revisited',
         'A survey of replication protocols.',                                          '2026-02-10', 'withdrawn', NULL);

INSERT INTO paper_keyword (paper_id, keyword) VALUES
 (1, 'learned index'), (1, 'machine learning'), (2, 'cardinality estimation'), (2, 'deep learning'),
 (3, 'joins'), (3, 'SSD'), (4, 'federated learning'), (5, 'keyword search'), (6, 'RAG'),
 (7, 'transactions'), (7, 'cloud'), (8, 'query rewriting'), (9, 'machine translation'),
 (10, 'GNN'), (10, 'fraud'), (11, 'time series'), (12, 'replication');

INSERT INTO paper_author (paper_id, author_id, author_position, is_corresponding) VALUES
 (1, 1, 1, TRUE),  (1, 6, 2, FALSE),
 (2, 5, 1, TRUE),  (2, 9, 2, FALSE),
 (3, 6, 1, TRUE),
 (4, 8, 1, TRUE),  (4, 11, 2, FALSE),
 (5, 2, 1, TRUE),  (5, 9, 2, FALSE),
 (6, 2, 1, TRUE),
 (7, 9, 1, TRUE),  (7, 1, 2, FALSE),
 (8, 11, 1, TRUE),
 (9, 8, 1, TRUE),
 (10, 6, 1, TRUE), (10, 11, 2, FALSE), (10, 2, 3, FALSE),
 (11, 5, 1, TRUE),
 (12, 9, 1, TRUE), (12, 2, 2, FALSE);   -- Amina co-authors but is NOT corresponding -> kept in 4.1

INSERT INTO paper_version (paper_id, version_no, file_location, uploaded_at, change_note) VALUES
 (1, 1, 'files/p1/v1.pdf', '2026-01-20 10:00', NULL),
 (1, 2, 'files/p1/v2.pdf', '2026-03-01 12:30', 'Addressed reviewer comments'),
 (1, 4, 'files/p1/v4.pdf', '2026-04-10 09:15', 'Camera-ready (v3 skipped)'),
 (2, 1, 'files/p2/v1.pdf', '2026-01-25 11:00', NULL),
 (3, 1, 'files/p3/v1.pdf', '2026-01-28 08:00', NULL),
 (4, 1, 'files/p4/v1.pdf', '2026-01-30 17:00', NULL),
 (4, 2, 'files/p4/v2.pdf', '2026-02-05 17:00', 'Fixed typos'),
 (5, 1, 'files/p5/v1.pdf', '2026-01-15 09:00', NULL),
 (6, 1, 'files/p6/v1.pdf', '2026-01-18 09:00', NULL),
 (7, 1, 'files/p7/v1.pdf', '2026-02-20 10:00', NULL),
 (7, 3, 'files/p7/v3.pdf', '2026-05-01 10:00', 'Final version'),
 (8, 1, 'files/p8/v1.pdf', '2026-02-22 10:00', NULL),
 (9, 1, 'files/p9/v1.pdf', '2026-02-25 10:00', NULL),
 (10, 1, 'files/p10/v1.pdf', '2026-02-26 10:00', NULL),
 (11, 1, 'files/p11/v1.pdf', '2026-02-27 10:00', NULL),
 (12, 1, 'files/p12/v1.pdf', '2026-02-10 10:00', NULL);

-- Completed reviews. Counts per reviewer: 3->5, 4->3, 10->3, 12->2, 1->1, 5->1, 7->0, 8->0 (avg 1.875)
INSERT INTO review (review_id, paper_id, reviewer_id, overall_score, recommendation,
                    comments_for_authors, confidential_comments, review_submission_date) VALUES
 (1,  1, 3,  5, 'accept', 'Strong contribution.',          NULL,                 '2026-03-20'),
 (2,  1, 4,  4, 'accept', 'Good experiments.',             NULL,                 '2026-03-21'),
 (3,  2, 3,  4, 'accept', 'Clear and well motivated.',     NULL,                 '2026-03-22'),
 (4,  2, 10, 5, 'accept', 'Excellent results.',            'Best paper candidate','2026-03-23'),
 (5,  3, 4,  2, 'reject', 'Limited novelty.',              NULL,                 '2026-03-24'),
 (6,  3, 10, 1, 'reject', 'Evaluation is weak.',           NULL,                 '2026-03-25'),
 (7,  3, 1,  3, 'reject', 'Borderline.',                   NULL,                 '2026-03-26'),
 (8,  5, 3,  3, 'accept', 'Reasonable idea.',              NULL,                 '2026-03-10'),
 (9,  4, 5,  3, 'accept', 'Promising direction.',          NULL,                 '2026-03-27'),
 (10, 7, 3,  5, 'accept', 'Very solid systems paper.',     NULL,                 '2026-04-15'),
 (11, 7, 12, 4, 'accept', 'Well written.',                 NULL,                 '2026-04-16'),
 (12, 9, 10, 2, 'reject', 'Dataset too small.',            NULL,                 '2026-04-17'),
 (13, 9, 4,  2, 'reject', 'Baselines missing.',            NULL,                 '2026-04-18'),
 (14, 10, 12, 5, 'accept', 'Impactful application.',       NULL,                 '2026-04-19'),
 (15, 11, 3, 4, 'accept', 'Nice compression scheme.',      NULL,                 '2026-04-20');

-- Advance SERIAL sequences past the explicit ids.
SELECT setval(pg_get_serial_sequence('app_user', 'user_id'),                 (SELECT MAX(user_id) FROM app_user));
SELECT setval(pg_get_serial_sequence('conference', 'conference_id'),         (SELECT MAX(conference_id) FROM conference));
SELECT setval(pg_get_serial_sequence('track', 'track_id'),                   (SELECT MAX(track_id) FROM track));
SELECT setval(pg_get_serial_sequence('conference_session', 'session_id'),    (SELECT MAX(session_id) FROM conference_session));
SELECT setval(pg_get_serial_sequence('paper', 'paper_id'),                   (SELECT MAX(paper_id) FROM paper));
SELECT setval(pg_get_serial_sequence('review', 'review_id'),                 (SELECT MAX(review_id) FROM review));
