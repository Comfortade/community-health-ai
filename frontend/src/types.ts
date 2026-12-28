export type Role = "patient" | "clinician" | "facility";
export type Urgency =
  | "unassessed"
  | "immediate"
  | "urgent"
  | "lower_assessed_urgency"
  | "uncertain";
export type JourneyStatus =
  | "awaiting_referral"
  | "en_route"
  | "arrived"
  | "admitted"
  | "receiving_care"
  | "completed";

export interface WorkflowResponse {
  case_id: string;
  status: string;
  observation_count: number;
  clarification_questions: string[];
  clinical_urgency: "unassessed";
  professional_review_required: boolean;
}

export interface FacilityMatch {
  facility_id: string;
  name: string;
  facility_type: string;
  latitude: number;
  longitude: number;
  address: string;
  capabilities: Record<string, string>;
  emergency_services: string;
  availability: "available" | "unavailable" | "unknown";
  data_source: string;
  last_verified_at: string | null;
  simulated: boolean;
  straight_line_meters: number;
  route_distance_meters: number | null;
  route_duration_seconds: number | null;
  reasons: string[];
  limitations: string[];
}

export interface Referral {
  id: string;
  case_id: string;
  facility_id: string;
  status: "pending" | "accepted" | "declined" | "expired" | "cancelled";
  journey_status: JourneyStatus;
  emergency_advice: string;
  created_at: string;
  accepted_at: string | null;
}

export interface ProfessionalCase {
  case_id: string;
  assessment_status: string;
  clinical_urgency: Urgency;
  reported_complaint: string;
  created_at: string;
  demonstration: true;
}

export interface ProfessionalCaseDetail extends ProfessionalCase {
  status: string;
  suspected_injury_categories: string[];
  summary: string | null;
  observations: Array<Record<string, unknown>>;
  missing_information: string[];
  conflicts: Array<Record<string, unknown>>;
  references: Array<Record<string, unknown>>;
  evidence: Array<{
    id: string;
    modality: "text" | "audio" | "image";
    content: string | null;
    source_provenance: Record<string, unknown>;
    processing_status: string;
    file_available: boolean;
  }>;
  events: Array<{ id: string; event_type: string; actor: string; created_at: string }>;
}

export interface DemoNotification {
  id: number;
  event_id: string;
  event_type: string;
  payload: Record<string, unknown>;
  simulated: boolean;
  created_at: string;
}
