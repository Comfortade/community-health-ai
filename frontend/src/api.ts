import type {
  DemoNotification,
  FacilityMatch,
  JourneyStatus,
  ProfessionalCase,
  ProfessionalCaseDetail,
  Referral,
  WorkflowResponse,
} from "./types";

const baseUrl = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8765";

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

export class ApiClient {
  constructor(private readonly token: string) {}

  private async request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const headers = new Headers(init.headers);
    if (this.token) headers.set("Authorization", `Bearer ${this.token}`);
    if (init.body && !(init.body instanceof FormData)) {
      headers.set("Content-Type", "application/json");
    }
    const response = await fetch(`${baseUrl}${path}`, { ...init, headers, credentials: "include" });
    if (!response.ok) {
      const body = await response.json().catch(() => ({ detail: response.statusText }));
      throw new ApiError(body.detail ?? "The request could not be completed.", response.status);
    }
    if (response.status === 204) return undefined as T;
    return (await response.json()) as T;
  }

  health() {
    return this.request<{ status: string }>("/health");
  }

  status() {
    return this.request<{ inference_mode: "local" | "mock" }>("/api/v1/status");
  }

  createPatient(language: "en" | "pcm") {
    return this.request<{ id: string }>("/api/v1/patients", {
      method: "POST",
      body: JSON.stringify({ preferred_language: language, age_group: "adult" }),
    });
  }

  createGuestSession(preferredName: string, ageGroup: string | null, language: "en" | "pcm") {
    return this.request<{ patient_id: string; expires_at: string }>("/api/v1/guest-sessions", {
      method: "POST",
      body: JSON.stringify({ preferred_name: preferredName || null, age_group: ageGroup, preferred_language: language }),
    });
  }

  revokeGuestSession() {
    return this.request<void>("/api/v1/guest-sessions", { method: "DELETE" });
  }

  currentGuestSession() {
    return this.request<{
      patient_id: string; preferred_language: "en" | "pcm"; case_id: string | null;
      complaint: string | null; referral_id: string | null;
    }>("/api/v1/guest-sessions/current");
  }

  createCase(patientId: string, complaint: string, language: "en" | "pcm") {
    return this.request<{ id: string }>("/api/v1/cases", {
      method: "POST",
      body: JSON.stringify({
        patient_id: patientId,
        original_patient_complaint: complaint,
        language,
        suspected_injury_categories: [],
      }),
    });
  }

  async addTextEvidence(caseId: string, content: string): Promise<{ id: string }> {
    const data = new FormData();
    data.set("modality", "text");
    data.set("content", content);
    return this.request(`/api/v1/cases/${caseId}/evidence`, { method: "POST", body: data });
  }

  async addUpload(caseId: string, file: File, modality: "audio" | "image"): Promise<{ id: string }> {
    const data = new FormData();
    data.set("modality", modality);
    data.set("upload", file);
    return this.request(`/api/v1/cases/${caseId}/evidence`, { method: "POST", body: data });
  }

  transcribe(caseId: string, evidenceId: string) {
    return this.request<{ transcript: string; language: "en" | "pcm"; inference: string; evidence_id: string }>(
      `/api/v1/cases/${caseId}/evidence/${evidenceId}/transcript`, { method: "POST" },
    );
  }

  process(caseId: string, observations: unknown[]) {
    return this.request<WorkflowResponse>(`/api/v1/cases/${caseId}/process`, {
      method: "POST",
      body: JSON.stringify({ observations }),
    });
  }

  clarify(caseId: string, observations: unknown[]) {
    return this.request<WorkflowResponse>(`/api/v1/cases/${caseId}/clarifications`, {
      method: "POST",
      body: JSON.stringify({ observations }),
    });
  }

  assessment(caseId: string) {
    return this.request<Record<string, unknown>>(`/api/v1/cases/${caseId}/assessment`);
  }

  saveConsent(caseId: string, latitude: number, longitude: number, locationIsSynthetic: boolean) {
    return this.request(`/api/v1/cases/${caseId}/consent`, {
      method: "POST",
      body: JSON.stringify({
        share_case_details: true,
        share_location: true,
        location_is_synthetic: locationIsSynthetic,
        latitude,
        longitude,
      }),
    });
  }

  searchFacilities(caseId: string, requiredCapabilities: string[]) {
    return this.request<FacilityMatch[]>("/api/v1/facilities/search", {
      method: "POST",
      body: JSON.stringify({
        case_id: caseId,
        required_capabilities: requiredCapabilities,
        requirements_source: "synthetic_scenario",
      }),
    });
  }

  createReferral(caseId: string, facilityId: string) {
    return this.request<Referral>(`/api/v1/cases/${caseId}/referrals`, {
      method: "POST",
      body: JSON.stringify({ facility_id: facilityId, idempotency_key: crypto.randomUUID() }),
    });
  }

  referral(referralId: string) {
    return this.request<Referral>(`/api/v1/referrals/${referralId}`);
  }

  journey(referralId: string, journeyStatus: JourneyStatus) {
    return this.request<Referral>(`/api/v1/referrals/${referralId}/journey`, {
      method: "PATCH",
      body: JSON.stringify({ journey_status: journeyStatus }),
    });
  }

  professionalQueue(urgency?: string) {
    const suffix = urgency ? `?urgency=${encodeURIComponent(urgency)}` : "";
    return this.request<ProfessionalCase[]>(`/api/v1/professional/cases${suffix}`);
  }

  facilityInbox() {
    return this.request<Referral[]>("/api/v1/facility/referrals");
  }

  caseDetail(caseId: string) {
    return this.request<ProfessionalCaseDetail>(`/api/v1/professional/cases/${caseId}`);
  }

  reviewCase(caseId: string, urgency: string, evidenceIds: string[]) {
    return this.request(`/api/v1/cases/${caseId}/clinical-review`, {
      method: "POST",
      body: JSON.stringify({ clinical_urgency: urgency, evidence_ids: evidenceIds }),
    });
  }

  referralAction(referralId: string, action: "accept" | "decline") {
    return this.request<Referral>(`/api/v1/referrals/${referralId}/${action}`, { method: "POST" });
  }

  async evidenceBlob(evidenceId: string): Promise<Blob> {
    const response = await fetch(`${baseUrl}/api/v1/evidence/${evidenceId}/content`, {
      headers: this.token ? { Authorization: `Bearer ${this.token}` } : {}, credentials: "include",
    });
    if (!response.ok) throw new ApiError("The private upload could not be opened.", response.status);
    return response.blob();
  }

  async notifications(after = 0): Promise<DemoNotification[]> {
    return this.request(`/api/v1/notifications?after_sequence=${after}`);
  }
}

export function openNotificationStream(
  token: string,
  scopeKey: string,
  onNotification: (event: DemoNotification) => void,
): AbortController {
  const controller = new AbortController();
  const baseUrl = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8765";
  void (async () => {
    const cursorKey = `notification-cursor:${scopeKey}`;
    let cursor = Number(sessionStorage.getItem(cursorKey) ?? "0");
    while (!controller.signal.aborted) {
      try {
        const eventHeaders: Record<string, string> = { "Last-Event-ID": String(cursor) };
        if (token) eventHeaders.Authorization = `Bearer ${token}`;
        const response = await fetch(`${baseUrl}/api/v1/notifications/events`, {
          headers: eventHeaders, credentials: "include",
          signal: controller.signal,
        });
        if (!response.ok || !response.body) throw new Error("Notification stream unavailable");
        const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
        let buffer = "";
        while (!controller.signal.aborted) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += value;
          const frames = buffer.split("\n\n");
          buffer = frames.pop() ?? "";
          for (const frame of frames) {
            const id = Number(frame.match(/^id: (\d+)$/m)?.[1]);
            const data = frame.match(/^data: (.+)$/m)?.[1];
            if (!id || !data) continue;
            cursor = Math.max(cursor, id);
            sessionStorage.setItem(cursorKey, String(cursor));
            onNotification({
              id,
              event_id: String(id),
              event_type: frame.match(/^event: (.+)$/m)?.[1] ?? "message",
              payload: JSON.parse(data) as Record<string, unknown>,
              simulated: true,
              created_at: new Date().toISOString(),
            });
          }
        }
      } catch {
        if (!controller.signal.aborted) await new Promise((resolve) => setTimeout(resolve, 1500));
      }
    }
  })();
  return controller;
}
