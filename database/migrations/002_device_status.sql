-- 002: device status reports and admin retry requests

alter table camera_devices
  add column if not exists reported_state jsonb not null default '{}'::jsonb;

alter table upload_jobs
  add column if not exists retry_requested boolean not null default false;

create index if not exists upload_jobs_device_idx on upload_jobs (device_id, created_at desc);
create index if not exists photos_device_idx on photos (device_id);