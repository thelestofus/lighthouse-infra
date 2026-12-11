SELECT pg_create_physical_replication_slot('hackathon_reader', true)
WHERE NOT EXISTS (
  SELECT FROM pg_replication_slots WHERE slot_name = 'hackathon_reader'
);
