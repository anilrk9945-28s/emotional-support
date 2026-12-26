export type UserRole = "guardian" | "patient";

export interface User {
  id: string;
  role: UserRole;
  email: string | null;
  phone: string | null;
  is_active: boolean;
  last_login_at: string | null;
}

export interface Guardian {
  id: string;
  user_id: string;
  full_name: string;
  email: string | null;
  phone: string | null;
  relationship_default: string | null;
  preferred_language: string;
  notify_sms: boolean;
  notify_email: boolean;
  notify_dashboard: boolean;
  terms_accepted: boolean;
}

export interface Patient {
  id: string;
  full_name: string;
  affectionate_name: string;
  age: number | null;
  date_of_birth: string | null;
  mobile_number: string;
  email: string | null;
  preferred_language: string;
  device_type: "smartphone" | "keypad";
  relationship_with_guardian: string | null;
  emergency_contact_name: string | null;
  emergency_contact_number: string | null;
  communication_preference: string;
  reminder_delivery_preference: string;
  emotional_tone: string;
  timezone: string;
  accessibility_preferences: Record<string, boolean>;
  consent_status: "granted" | "pending" | "revoked";
  consent_method: string | null;
  consent_recorded_at: string | null;
  consent_notes?: string | null;
  response_wait_minutes: number;
  followup_wait_minutes: number;
  send_followup_reminder: boolean;
  max_retries: number;
  has_access_pin: boolean;
  is_active: boolean;
  active_medications_count?: number;
}

export interface MedicationSchedule {
  id: string;
  medication_id: string;
  slot_label: "morning" | "afternoon" | "evening" | "night" | "custom";
  reminder_time: string;
  days_of_week: number[];
  is_active: boolean;
}

export interface Medication {
  id: string;
  patient_id: string;
  patient_name: string | null;
  medicine_name: string;
  dosage: string;
  instructions: string | null;
  start_date: string;
  end_date: string | null;
  frequency: string;
  reminders_per_day: number;
  notes: string | null;
  clinician_name: string | null;
  clinician_contact: string | null;
  status: "active" | "paused" | "deactivated";
  schedules: MedicationSchedule[];
}

export interface MedicationEvent {
  id: string;
  patient_id: string;
  patient_name: string | null;
  medication_id: string;
  medicine_name: string | null;
  dosage: string | null;
  instructions: string | null;
  schedule_id: string;
  slot_label: string;
  scheduled_for_utc: string;
  scheduled_local_date: string;
  scheduled_local_time: string;
  notification_sent_at: string | null;
  followup_sent_at: string | null;
  delivered_at: string | null;
  response_received_at: string | null;
  response_channel: string | null;
  status:
    | "scheduled"
    | "sent"
    | "delivered"
    | "acknowledged_taken"
    | "reported_not_taken"
    | "deferred"
    | "no_response"
    | "failed_delivery";
  retry_count: number;
  reminder_text: string | null;
  reminder_language: string | null;
  generated_audio_id: string | null;
  audio_available: boolean;
  voice_sample_id?: string | null;
  voice_sample_available?: boolean;
  voice_sample_speaker?: string | null;
  delivery_detail: string | null;
  memory_video_id: string | null;
  is_patient_reported: boolean;
}

export interface VoiceSample {
  id: string;
  patient_id: string;
  speaker_name: string;
  speaker_relationship: string;
  language: string;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  duration_seconds: number | null;
  consent_id: string | null;
  consent_status: string;
  is_default_note?: boolean;
  created_at: string;
}

export interface VoiceModel {
  id: string;
  patient_id: string;
  consent_id: string | null;
  consent_status: string;
  display_name: string;
  provider: string;
  has_provider_voice_id: boolean;
  language: string;
  is_default: boolean;
  status: "pending" | "ready" | "unconfigured" | "failed" | "revoked";
  status_message: string | null;
  is_ai_generated: boolean;
  disclosure: string;
  created_at: string;
}

export interface VoiceConsent {
  id: string;
  patient_id: string;
  speaker_name: string;
  speaker_contact: string | null;
  authorization_statement: string;
  consent_method: string;
  is_authorized: boolean;
  status: "active" | "revoked";
  granted_at: string;
  revoked_at: string | null;
  revocation_reason: string | null;
}

export interface NotificationLog {
  id: string;
  guardian_id?: string | null;
  patient_id: string | null;
  event_id: string | null;
  alert_type: string;
  channel: string;
  recipient: string | null;
  subject: string;
  body: string;
  status: string;
  provider: string | null;
  provider_message_id?: string | null;
  error_message: string | null;
  retry_count: number;
  is_read: boolean;
  created_at: string;
}

export interface TelephonyCallLog {
  id: string;
  patient_id: string;
  event_id: string | null;
  direction: string;
  to_number: string;
  provider: string;
  provider_call_sid: string | null;
  status: string;
  dtmf_digit: string | null;
  duration_seconds: number | null;
  error_message: string | null;
  created_at: string;
}

export interface FamilyMemory {
  id: string;
  patient_id: string;
  title: string;
  description: string | null;
  category: string;
  media_type: "image" | "video" | "text";
  has_media: boolean;
  original_filename: string | null;
  mime_type: string | null;
  emotional_message: string | null;
  language: string;
  consent_confirmed: boolean;
  approved_for_video: boolean;
  created_at: string;
}

export interface MemoryVideo {
  id: string;
  patient_id: string;
  title: string;
  narration_text: string;
  subtitles: {
    index: number;
    memory_id: string | null;
    text: string;
    start_seconds: number;
    duration_seconds: number;
    scene_label?: string;
    visual_theme?: string;
    narration?: string;
  }[];
  language: string;
  memory_ids: string[];
  narration_audio_id: string | null;
  provider: string;
  status: "queued" | "generating" | "ready" | "storyboard_ready" | "failed" | "unconfigured";
  status_message: string | null;
  has_video_file: boolean;
  duration_seconds: number | null;
  background_music_license: string | null;
  play_count: number;
  last_played_at: string | null;
  is_ai_generated: boolean;
  disclosure: string;
  created_at: string;
}

export interface EmergencyContact {
  id: string;
  patient_id: string;
  name: string;
  relationship: string;
  phone_number: string;
  email: string | null;
  priority_order: number;
  notes: string | null;
}

export type IntegrationConnectionStatus =
  | "connected"
  | "needs_credentials"
  | "disabled"
  | "connection_failed";

export interface IntegrationStatusMap {
  [key: string]: {
    provider?: string;
    backend?: string;
    configured: boolean;
    status?: IntegrationConnectionStatus;
    tested?: boolean;
    status_message?: string;
    optional?: boolean;
    route?: string | null;
    required_env: string[];
    ffmpeg_available?: boolean;
    is_vercel?: boolean;
    mode?: string;
  };
}

export interface LanguageOption {
  code: string;
  name: string;
  native_name: string;
  tts_code: string;
  default_name: string;
}
