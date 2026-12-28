import { useEffect, useRef, useState, type FormEvent } from "react";
import { CircleMarker, MapContainer, Popup, TileLayer } from "react-leaflet";
import { ApiClient, ApiError, openNotificationStream } from "./api";
import type {
  DemoNotification,
  FacilityMatch,
  ProfessionalCase,
  ProfessionalCaseDetail,
  Referral,
  Role,
  Urgency,
  WorkflowResponse,
} from "./types";

type Language = "en" | "pcm";
type Login = { role: Role; token: string };

const copy = {
  en: {
    welcome: "Community Health AI", choose: "Choose a language", intake: "Patient intake",
    question: "How are you feeling, and what happened?", submit: "Save and continue",
    progress: "Assessment progress", clarify: "Clarification", summary: "Assessment summary",
    facilities: "Facility matching", tracking: "Referral tracking", language: "Language",
  },
  pcm: {
    welcome: "Community Health AI", choose: "Choose your language", intake: "Tell us wetin happen",
    question: "How body dey, and wetin happen?", submit: "Save and continue",
    progress: "Processing update", clarify: "Make we clarify", summary: "Your summary",
    facilities: "Find a demo facility", tracking: "Referral update", language: "Language",
  },
} satisfies Record<Language, Record<string, string>>;

const demoTokens: Record<Role, string> = {
  patient: "REMOVED_STATIC_DEMO_CREDENTIAL",
  clinician: "REMOVED_STATIC_DEMO_CREDENTIAL",
  facility: "REMOVED_STATIC_DEMO_CREDENTIAL",
};

function readLogin(): Login | null {
  const token = sessionStorage.getItem("demo-token");
  const role = sessionStorage.getItem("demo-role") as Role | null;
  return token && role ? { token, role } : null;
}

export default function App() {
  const [login, setLogin] = useState<Login | null>(readLogin);
  const [role, setRole] = useState<Role>("patient");
  const [token, setToken] = useState(demoTokens.patient);
  if (!login) {
    return (
      <LoginPage role={role} token={token} setRole={(next) => { setRole(next); setToken(demoTokens[next]); }}
        setToken={setToken} onLogin={() => {
          const next = { role, token: token.trim() };
          sessionStorage.setItem("demo-role", next.role);
          sessionStorage.setItem("demo-token", next.token);
          sessionStorage.removeItem("notification-cursor");
          setLogin(next);
        }} />
    );
  }
  const client = new ApiClient(login.token);
  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="#home">CH<span>AI</span></a>
        <div className="topbar-actions">
          <span className="role-badge">{login.role} portal</span>
          <button className="quiet-button" onClick={() => {
            sessionStorage.clear(); setLogin(null);
          }}>Sign out</button>
        </div>
      </header>
      <div className="demo-banner" role="note">
        Demonstration mode · Synthetic information only · No real hospital is contacted
      </div>
      {login.role === "patient" ? <PatientPortal client={client} token={login.token} /> :
        <ProfessionalPortal client={client} role={login.role} token={login.token} />}
    </div>
  );
}

function LoginPage(props: {
  role: Role; token: string; setRole: (role: Role) => void; setToken: (token: string) => void;
  onLogin: () => void;
}) {
  return (
    <main className="login-wrap">
      <div className="demo-banner">Demonstration mode · Synthetic information only</div>
      <section className="login-card" aria-labelledby="login-heading">
        <div className="brand large">CH<span>AI</span></div>
        <p className="eyebrow">COMMUNITY HEALTH · NIGERIA</p>
        <h1 id="login-heading">Welcome</h1>
        <p>Choose a demonstration portal. Credentials are configured for local use only.</p>
        <label htmlFor="role">Portal</label>
        <select id="role" value={props.role} onChange={(event) => props.setRole(event.target.value as Role)}>
          <option value="patient">Patient</option>
          <option value="clinician">Healthcare professional · review</option>
          <option value="facility">Healthcare professional · facility</option>
        </select>
        <label htmlFor="token">Demo access token</label>
        <input id="token" value={props.token} onChange={(event) => props.setToken(event.target.value)} />
        <button className="primary full" onClick={props.onLogin}>Continue to demo</button>
      </section>
    </main>
  );
}

function PatientPortal({ client, token }: { client: ApiClient; token: string }) {
  const [language, setLanguage] = useState<Language>("en");
  const [page, setPage] = useState("welcome");
  const [complaint, setComplaint] = useState("");
  const [transcriptCorrection, setTranscriptCorrection] = useState("");
  const [uploads, setUploads] = useState<File[]>([]);
  const [caseId, setCaseId] = useState<string | null>(null);
  const [workflow, setWorkflow] = useState<WorkflowResponse | null>(null);
  const [answers, setAnswers] = useState(["", "", ""]);
  const [assessment, setAssessment] = useState<Record<string, unknown> | null>(null);
  const [facilities, setFacilities] = useState<FacilityMatch[]>([]);
  const [referral, setReferral] = useState<Referral | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [shareDetails, setShareDetails] = useState(false);
  const [shareLocation, setShareLocation] = useState(false);
  const t = copy[language];

  async function submitIntake() {
    if (!complaint.trim()) return;
    setBusy(true); setError("");
    try {
      const patient = await client.createPatient(language);
      const intakeText = complaint.trim() ||
        "Audio uploaded; transcription is unavailable in this demonstration.";
      const created = await client.createCase(patient.id, intakeText, language);
      setCaseId(created.id);
      const textEvidence = complaint.trim() ? await client.addTextEvidence(created.id, complaint.trim()) : null;
      const uploadedEvidence: Array<{ id: string; modality: "audio" | "image" }> = [];
      for (const file of uploads) {
        const modality = file.type.startsWith("audio/") ? "audio" : "image";
        const evidence = await client.addUpload(created.id, file, modality);
        uploadedEvidence.push({ id: evidence.id, modality });
      }
      const observations: unknown[] = [];
      if (complaint.trim() && textEvidence) observations.push({
        evidence_id: textEvidence.id, modality: "text", observation_type: "patient_reported",
        value: complaint.trim(), normalized_concept: "patient_reported", state: "positive",
        supporting_source: complaint.trim(), model_identifier: "patient-entered",
        model_revision: "ui-demo-v1", verification_state: "patient_confirmed",
        limitations: ["No model inference was run for this demonstration submission."],
      });
      if (transcriptCorrection.trim()) {
        const audioEvidence = uploadedEvidence.find((item) => item.modality === "audio");
        if (audioEvidence) observations.push({
          evidence_id: audioEvidence.id, modality: "audio", observation_type: "patient_corrected_transcript",
          value: transcriptCorrection.trim(), normalized_concept: "patient_corrected_transcript",
          state: "positive", supporting_source: transcriptCorrection.trim(),
          model_identifier: "patient-entered", model_revision: "ui-demo-v1",
          verification_state: "patient_confirmed",
          limitations: ["Patient-entered transcript correction; no ASR inference."],
        });
      }
      if (observations.length === 0) {
        const audioEvidence = uploadedEvidence.find((item) => item.modality === "audio");
        if (!audioEvidence) throw new Error("Add a description or an audio recording to continue.");
        observations.push({
          evidence_id: audioEvidence.id, modality: "audio", observation_type: "transcription_status",
          value: "Speech transcription is unavailable in this demo.",
          normalized_concept: "speech_transcription", state: "unavailable",
          supporting_source: "Audio was saved; no transcript was generated.",
          model_identifier: "not-run", model_revision: "ui-demo-v1",
          limitations: ["No speech model was run."],
        });
      }
      const result = await client.process(created.id, observations);
      setWorkflow(result);
      setPage("progress");
      window.setTimeout(() => setPage("clarification"), 450);
    } catch (caught) {
      setError(message(caught));
    } finally { setBusy(false); }
  }

  async function submitClarification(event: FormEvent) {
    event.preventDefault();
    if (!caseId) return;
    setBusy(true); setError("");
    try {
      const concepts = ["body_location", "mechanism", "onset"];
      const observations: unknown[] = [];
      for (const [index, answer] of answers.entries()) {
        if (!answer.trim()) continue;
        const evidence = await client.addTextEvidence(caseId, answer.trim());
        observations.push({
          evidence_id: evidence.id, modality: "text", observation_type: "patient_clarification",
          value: answer.trim(), normalized_concept: concepts[index], state: "positive",
          supporting_source: answer.trim(), model_identifier: "patient-entered",
          model_revision: "ui-demo-v1", verification_state: "patient_confirmed",
          limitations: ["Patient-provided clarification; no clinical inference."],
        });
      }
      if (observations.length === 0) {
        setError("Answer at least one question or return to your intake.");
        return;
      }
      const result = await client.clarify(caseId, observations);
      setWorkflow(result);
      const data = await client.assessment(caseId);
      setAssessment(data);
      setPage("summary");
    } catch (caught) { setError(message(caught)); }
    finally { setBusy(false); }
  }

  async function findFacilities() {
    if (!caseId) return;
    setBusy(true); setError("");
    try {
      await client.saveConsent(caseId);
      setFacilities(await client.searchFacilities(caseId, ["first_aid"]));
      setPage("facilities");
    } catch (caught) { setError(message(caught)); }
    finally { setBusy(false); }
  }

  async function referTo(facility: FacilityMatch) {
    if (!caseId) return;
    setBusy(true); setError("");
    try {
      const created = await client.createReferral(caseId, facility.facility_id);
      setReferral(created); setNotice("Referral created in demonstration mode."); setPage("tracking");
    } catch (caught) { setError(message(caught)); }
    finally { setBusy(false); }
  }

  useEffect(() => {
    if (page !== "tracking" || !referral) return;
    const stream = openNotificationStream(token, "patient", (event) => {
      if (event.payload.referral_id !== referral.id) return;
      const journeyStatus = event.payload.journey_status;
      setReferral((current) => current ? {
        ...current,
        status: event.event_type === "referral_accepted" ? "accepted" : current.status,
        journey_status: typeof journeyStatus === "string" ? journeyStatus as Referral["journey_status"] : current.journey_status,
      } : current);
      setNotice(`Simulated referral update received: ${event.event_type.replaceAll("_", " ")}.`);
      void client.referral(referral.id).then(setReferral).catch((caught) => setError(message(caught)));
    });
    return () => stream.abort();
  }, [page, referral?.id, token]);

  return (
    <main className="page-wrap">
      <div className="emergency-note" role="note">
        If this may be an emergency, seek emergency care now. Do not wait for a digital response.
      </div>
      {error && <div className="error" role="alert">{error}</div>}
      {notice && <div className="success" role="status">{notice}</div>}

      {page === "welcome" && <section className="hero panel">
        <p className="eyebrow">PATIENT PORTAL</p><h1>{t.welcome}</h1>
        <p>Share what you are experiencing in your own words. A diagnosis is not required.</p>
        <h2>{t.choose}</h2>
        <div className="language-grid">
          <button className={language === "en" ? "language-card selected" : "language-card"}
            onClick={() => setLanguage("en")}><strong>English</strong><span>Continue in English</span></button>
          <button className={language === "pcm" ? "language-card selected" : "language-card"}
            onClick={() => setLanguage("pcm")}><strong>Nigerian Pidgin</strong><span>Make we continue</span></button>
        </div>
        <button className="primary" onClick={() => setPage("intake")}>Continue</button>
      </section>}

      {page === "intake" && <section className="panel form-panel">
        <StepLabel step="01" title={t.intake} />
        <label htmlFor="complaint">{t.question}</label>
        <textarea id="complaint" rows={6} value={complaint} maxLength={10000}
          onChange={(event) => setComplaint(event.target.value)} placeholder="Describe it in your own words…" />
        <div className="field-help">You do not need medical terms or a diagnosis.</div>
        <AudioRecorder onRecorded={(file) => setUploads((current) => [...current, file])} />
        <label htmlFor="uploads">Add optional audio or photographs</label>
        <input id="uploads" type="file" multiple accept="audio/wav,audio/ogg,audio/mpeg,audio/flac,image/jpeg,image/png,image/webp"
          onChange={(event) => setUploads(Array.from(event.target.files ?? []))} />
        {uploads.length > 0 && <p className="field-help">{uploads.length} file(s) ready for private upload.</p>}
        {uploads.some((file) => file.type.startsWith("audio/")) && <label htmlFor="transcript-correction">
          Optional transcript text or correction
          <textarea id="transcript-correction" rows={3} value={transcriptCorrection}
            onChange={(event) => setTranscriptCorrection(event.target.value)}
            placeholder="Type what you heard, or correct a transcript you prepared yourself." />
        </label>}
        <p className="subtle">This prototype saves uploads but does not run the speech or vision models from this screen.</p>
        <button className="primary" disabled={busy || (!complaint.trim() && !uploads.some((file) => file.type.startsWith("audio/")))}
          onClick={() => void submitIntake()}>
          {busy ? "Saving…" : t.submit}
        </button>
      </section>}

      {page === "progress" && <section className="panel progress-panel" aria-live="polite">
        <div className="spinner" aria-hidden="true" /><StepLabel step="02" title={t.progress} />
        <p>Saving your patient-reported text and checking which details you chose to provide.</p>
        <p className="subtle">AI inference is not connected to this demo intake screen. Uploaded media remains marked for processing.</p>
        <p className="status-pill">Professional review required · urgency unassessed</p>
      </section>}

      {page === "clarification" && <section className="panel form-panel">
        <StepLabel step="03" title={t.clarify} />
        <p>These details help organize your report. Skip any question you cannot answer.</p>
        {(workflow?.clarification_questions ?? []).map((question) => <p className="question-chip" key={question}>{question}</p>)}
        <form onSubmit={(event) => void submitClarification(event)}>
          {["Which body part is affected?", "What happened just before it began?", "When did it begin?"]
            .map((question, index) => <label key={question}>{question}
              <input value={answers[index]} onChange={(event) => setAnswers((current) => current.map(
                (answer, answerIndex) => answerIndex === index ? event.target.value : answer,
              ))} />
            </label>)}
          <p className="subtle">You can correct these answers later. They remain patient-provided statements.</p>
          <button className="primary" disabled={busy}>{busy ? "Saving…" : "Save clarification"}</button>
        </form>
      </section>}

      {page === "summary" && <section className="panel">
        <StepLabel step="04" title={t.summary} />
        <div className="notice-box"><strong>Clinical urgency: Unassessed</strong>
          <p>A healthcare professional must review this case. This app has not made a clinical decision.</p></div>
        <h2>What you reported</h2><blockquote>{complaint}</blockquote>
        <h2>Structured patient-reported observations</h2>
        {Array.isArray(assessment?.reported_symptoms) && assessment.reported_symptoms.length > 0 ?
          <ul>{assessment.reported_symptoms.map((item, index) => {
            const value = item && typeof item === "object" && "value" in item ? String(item.value) : "";
            return <li key={index}>{value}</li>;
          })}</ul> : <p>Patient-provided details are still being collected.</p>}
        <h2>Follow-up information</h2>
        <ul>{answers.map((answer, index) => answer.trim() && <li key={index}>{answer}</li>)}</ul>
        <h2>Injury categories</h2><p>No injury category has been professionally confirmed.</p>
        <h2>Visual observations</h2><p>No model-generated visual observations are available in this demo flow.</p>
        <p className="subtle">Report status: {workflow?.status ?? "saved"}. Uploaded media has not been interpreted.</p>
        <div className="consent-box">
          <label className="checkbox-label"><input type="checkbox" checked={shareDetails}
            onChange={(event) => setShareDetails(event.target.checked)} />
            I consent to sharing this case with a selected demonstration facility.</label>
          <label className="checkbox-label"><input type="checkbox" checked={shareLocation}
            onChange={(event) => setShareLocation(event.target.checked)} />
            I consent to using the displayed fictional Lagos location for this demo search.</label>
        </div>
        <button className="primary" onClick={() => void findFacilities()}
          disabled={busy || !shareDetails || !shareLocation}>
          {busy ? "Finding demo facilities…" : "Find a demonstration facility"}
        </button>
      </section>}

      {page === "facilities" && <section className="panel">
        <StepLabel step="05" title={t.facilities} />
        <p>Using a fictional demonstration point in Lagos. No device location was collected.</p>
        {facilities.length > 0 && <FacilityMap facilities={facilities} />}
        {facilities.length === 0 ? <div className="empty-state">
          <h2>No fictional facility matches were found</h2>
          <p>Run the documented synthetic facility seed command, then try again.</p>
        </div> : facilities.map((facility) => <article className="facility-card" key={facility.facility_id}>
          <div className="facility-title"><div><h2>{facility.name}</h2><p>{facility.facility_type} · {facility.address}</p></div>
            <span className="status-pill">{facility.simulated ? "SIMULATED" : "Registry source"}</span></div>
          <p>Availability: <strong>{facility.availability}</strong> · Emergency services: {facility.emergency_services}</p>
          <p>Route: {facility.route_duration_seconds == null ? "Estimate unavailable" :
            `${Math.ceil(facility.route_duration_seconds / 60)} min · ${Math.round((facility.route_distance_meters ?? 0) / 100) / 10} km`}</p>
          <p>Capabilities: {Object.keys(facility.capabilities).length ? JSON.stringify(facility.capabilities) : "unknown"}</p>
          {facility.limitations.map((limitation) => <p className="subtle" key={limitation}>{limitation}</p>)}
          <button className="primary" onClick={() => void referTo(facility)} disabled={busy}>Create simulated referral</button>
        </article>)}
        <button className="text-button" onClick={() => setPage("summary")}>Back to summary</button>
      </section>}

      {page === "tracking" && referral && <section className="panel">
        <StepLabel step="06" title={t.tracking} />
        <p className="status-pill">Referral: {referral.status} · Journey: {referral.journey_status.replaceAll("_", " ")}</p>
        <p>{referral.emergency_advice}</p>
        {referral.status === "accepted" && referral.journey_status === "awaiting_referral" &&
          <button className="primary" onClick={() => void client.journey(referral.id, "en_route").then(setReferral).catch((e) => setError(message(e)))}>
            Confirm I am en route
          </button>}
        <ol className="journey-list">{["awaiting_referral", "en_route", "arrived", "admitted", "receiving_care", "completed"].map((step) =>
          <li className={step === referral.journey_status ? "current" : ""} key={step}>{step.replaceAll("_", " ")}</li>)}</ol>
      </section>}
    </main>
  );
}

function AudioRecorder({ onRecorded }: { onRecorded: (file: File) => void }) {
  const [active, setActive] = useState(false);
  const [error, setError] = useState("");
  const recorder = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);
  async function start() {
    setError("");
    if (!navigator.mediaDevices?.getUserMedia || !MediaRecorder.isTypeSupported("audio/ogg;codecs=opus")) {
      setError("This browser cannot record a supported Ogg file. Use the audio upload field instead.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const media = new MediaRecorder(stream, { mimeType: "audio/ogg;codecs=opus" });
      recorder.current = media; chunks.current = [];
      media.ondataavailable = (event) => { if (event.data.size) chunks.current.push(event.data); };
      media.onstop = () => {
        const file = new File(chunks.current, "recording.ogg", { type: "audio/ogg" });
        onRecorded(file); stream.getTracks().forEach((track) => track.stop()); setActive(false);
      };
      media.start(); setActive(true);
    } catch { setError("Microphone access was unavailable. You can upload an audio file instead."); }
  }
  return <div className="record-row">
    <button className="secondary" type="button" onClick={() => active ? recorder.current?.stop() : void start()}>
      {active ? "Stop recording" : "Record audio"}
    </button>
    {active && <span aria-live="polite">Recording…</span>}
    {error && <span className="error inline" role="alert">{error}</span>}
  </div>;
}

function FacilityMap({ facilities }: { facilities: FacilityMatch[] }) {
  const center: [number, number] = [6.5244, 3.3792];
  return <div className="map-wrap" aria-label="Map of fictional demonstration facilities">
    <MapContainer center={center} zoom={11} scrollWheelZoom={false}>
      <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
      {facilities.map((facility) => <CircleMarker key={facility.facility_id}
        center={[facility.latitude, facility.longitude]} radius={9} pathOptions={{ color: "#176b55", fillOpacity: 0.9 }}>
        <Popup>{facility.name} · {facility.simulated ? "Simulated" : "Reported source"}</Popup>
      </CircleMarker>)}
    </MapContainer>
  </div>;
}

function ProfessionalPortal({ client, role, token }: { client: ApiClient; role: Role; token: string }) {
  const [queue, setQueue] = useState<ProfessionalCase[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [detail, setDetail] = useState<ProfessionalCaseDetail | null>(null);
  const [notifications, setNotifications] = useState<DemoNotification[]>([]);
  const [urgency, setUrgency] = useState("");
  const [filter, setFilter] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [busy, setBusy] = useState(false);
  const [notificationVersion, setNotificationVersion] = useState(0);

  async function refresh() {
    try {
      if (role === "facility") {
        const refs = await client.facilityInbox();
        const cases = await Promise.all(refs.map((ref) => client.caseDetail(ref.case_id)));
        setQueue(cases.map((item) => ({
          case_id: item.case_id, assessment_status: item.status,
          clinical_urgency: item.clinical_urgency, reported_complaint: item.reported_complaint,
          created_at: new Date().toISOString(), demonstration: true,
        })));
      } else {
        const rank: Record<Urgency, number> = {
          immediate: 0, urgent: 1, uncertain: 2, lower_assessed_urgency: 3, unassessed: 4,
        };
        const cases = await client.professionalQueue(filter || undefined);
        setQueue(cases.sort((left, right) =>
          rank[left.clinical_urgency] - rank[right.clinical_urgency] ||
          left.created_at.localeCompare(right.created_at)));
      }
    } catch (caught) { setError(message(caught)); }
  }

  useEffect(() => { void refresh(); }, [filter, role]);
  useEffect(() => {
    const stream = openNotificationStream(token, role, (event) => {
      setNotifications((items) => [event, ...items].slice(0, 20));
      setNotificationVersion((version) => version + 1);
      void refresh();
    });
    return () => stream.abort();
  }, [token, role]);

  async function openCase(id: string) {
    setSelectedId(id); setError("");
    try { setDetail(await client.caseDetail(id)); }
    catch (caught) { setError(message(caught)); }
  }
  async function review() {
    if (!detail) return;
    setBusy(true); setError(""); setSuccess("");
    try {
      await client.reviewCase(detail.case_id, urgency as Urgency, detail.evidence.map((item) => item.id));
      setSuccess("Professional review saved with a protocol trace.");
      setDetail(await client.caseDetail(detail.case_id)); await refresh();
    } catch (caught) { setError(message(caught)); }
    finally { setBusy(false); }
  }

  return <main className="professional-layout">
    <aside className="professional-sidebar">
      <p className="eyebrow">{role === "facility" ? "FACILITY INBOX" : "CLINICAL REVIEW"}</p>
      <h1>Case dashboard</h1>
      <label htmlFor="urgency-filter">Filter by urgency</label>
      <select id="urgency-filter" value={filter} onChange={(event) => setFilter(event.target.value)} disabled={role === "facility"}>
        <option value="">All urgency levels</option><option value="immediate">Immediate</option>
        <option value="urgent">Urgent</option><option value="lower_assessed_urgency">Lower assessed urgency</option>
        <option value="uncertain">Uncertain</option><option value="unassessed">Unassessed</option>
      </select>
      <div className="case-list" aria-label="Incoming cases">
        {queue.map((item) => <button key={item.case_id}
          className={selectedId === item.case_id ? "case-list-item selected" : "case-list-item"}
          onClick={() => void openCase(item.case_id)}>
          <strong>{item.clinical_urgency.replaceAll("_", " ")}</strong>
          <span>{item.reported_complaint}</span>
          <small>{item.assessment_status.replaceAll("_", " ")}</small>
        </button>)}
        {queue.length === 0 && <p className="subtle">No consented cases in this demo inbox.</p>}
      </div>
      <NotificationPanel notifications={notifications} />
    </aside>

    <section className="professional-main">
      <div className="emergency-note">Demonstration mode · Confirmed updates are simulated.</div>
      {error && <div className="error" role="alert">{error}</div>}
      {success && <div className="success" role="status">{success}</div>}
      {!detail ? <div className="panel empty-state"><h2>Select a case</h2>
        <p>Only consented synthetic demonstration cases are shown here.</p></div> : <article className="panel case-detail">
        <p className="eyebrow">CASE {detail.case_id.slice(0, 8)}</p>
        <h1>{detail.reported_complaint}</h1>
        <div className="case-meta"><span>Urgency: <strong>{detail.clinical_urgency.replaceAll("_", " ")}</strong></span>
          <span>Workflow: {detail.status.replaceAll("_", " ")}</span></div>
        <h2>Evidence and source provenance</h2>
        <div className="evidence-grid">
          {detail.evidence.map((item) => <EvidenceCard key={item.id} item={item} client={client} />)}
          {detail.observations.map((item, index) => <div className="evidence-card" key={`obs-${index}`}>
            <strong>{String(item.observation_type ?? "Observation")}</strong>
            <p>{String(item.value ?? "")}</p>
            <small>Source: {String(item.supporting_source ?? "unknown")} · {String(item.verification_state ?? "unverified")}</small>
            <small>Model/source: {String(item.model_identifier ?? "not recorded")} · {String(item.model_revision ?? "")}</small>
            {Array.isArray(item.limitations) && <p className="subtle">{item.limitations.join("; ")}</p>}
          </div>)}
        </div>
        {detail.missing_information.length > 0 && <>
          <h2>Missing information</h2><ul>{detail.missing_information.map((item) => <li key={item}>{item}</li>)}</ul>
        </>}
        {detail.conflicts.length > 0 && <><h2>Conflicting observations</h2><pre>{JSON.stringify(detail.conflicts, null, 2)}</pre></>}
        <h2>Assessment source</h2><p>{detail.summary ?? "No clinician summary has been saved."}</p>
        {role === "clinician" && <section className="review-box">
          <h2>Professional review</h2><p>Urgency is a clinician-entered assessment. The protocol has no bundled rules.</p>
          <label htmlFor="urgency">Confirmed clinical urgency</label>
          <select id="urgency" value={urgency} onChange={(event) => setUrgency(event.target.value)}>
            <option value="">Choose a value</option><option value="immediate">Immediate</option>
            <option value="urgent">Urgent</option><option value="lower_assessed_urgency">Lower assessed urgency</option>
            <option value="uncertain">Uncertain</option><option value="unassessed">Unassessed</option>
          </select>
          <button className="primary" disabled={!urgency || busy} onClick={() => void review()}>
            {busy ? "Saving review…" : "Save clinical review"}
          </button>
        </section>}
        {role === "facility" && <FacilityActions detail={detail} client={client}
          refreshKey={notificationVersion} onDone={refresh} />}
        <h2>Event and audit history</h2>
        <ol className="audit-list">{detail.events.map((event) => <li key={event.id}>
          <strong>{event.event_type.replaceAll("_", " ")}</strong><span>{event.actor}</span>
          <time>{new Date(event.created_at).toLocaleString()}</time></li>)}</ol>
      </article>}
    </section>
  </main>;
}

function FacilityActions({ detail, client, refreshKey, onDone }: {
  detail: ProfessionalCaseDetail; client: ApiClient; refreshKey: number; onDone: () => void;
}) {
  const [referrals, setReferrals] = useState<Referral[]>([]);
  useEffect(() => { void client.facilityInbox().then(setReferrals).catch(() => setReferrals([])); },
    [detail.case_id, refreshKey]);
  const referral = referrals.find((item) => item.case_id === detail.case_id);
  if (!referral) return <p className="subtle">No active referral is available to this facility.</p>;
  const activeReferral = referral;
  async function action(type: "accept" | "decline") {
    await client.referralAction(activeReferral.id, type); onDone();
    setReferrals(await client.facilityInbox());
  }
  async function milestone(target: "arrived" | "admitted" | "receiving_care" | "completed") {
    const updated = await client.journey(activeReferral.id, target);
    setReferrals((current) => current.map((item) => item.id === updated.id ? updated : item));
    onDone();
  }
  return <section className="review-box"><h2>Referral controls</h2>
    <p>Referral status: {referral.status} · Journey: {referral.journey_status.replaceAll("_", " ")}</p>
    {referral.status === "pending" && <div className="button-row">
      <button className="primary" onClick={() => void action("accept")}>Accept referral</button>
      <button className="secondary" onClick={() => void action("decline")}>Decline referral</button>
    </div>}
    {referral.status === "accepted" && referral.journey_status === "en_route" &&
      <button className="primary" onClick={() => void milestone("arrived")}>Confirm patient arrived</button>}
    {referral.status === "accepted" && referral.journey_status === "arrived" &&
      <button className="primary" onClick={() => void milestone("admitted")}>Confirm admission</button>}
    {referral.status === "accepted" && referral.journey_status === "admitted" &&
      <button className="primary" onClick={() => void milestone("receiving_care")}>Confirm receiving care</button>}
    {referral.status === "accepted" && referral.journey_status === "receiving_care" &&
      <button className="primary" onClick={() => void milestone("completed")}>Complete care journey</button>}
  </section>;
}

function EvidenceCard({ item, client }: {
  item: ProfessionalCaseDetail["evidence"][number]; client: ApiClient;
}) {
  const [url, setUrl] = useState("");
  useEffect(() => {
    let objectUrl = "";
    if (item.file_available) {
      void client.evidenceBlob(item.id).then((blob) => {
        objectUrl = URL.createObjectURL(blob); setUrl(objectUrl);
      }).catch(() => setUrl(""));
    }
    return () => { if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [item.id, client]);
  return <div className="evidence-card">
    <strong>{item.modality} evidence · {item.processing_status.replaceAll("_", " ")}</strong>
    {item.content && <p>{item.content}</p>}
    {item.modality === "image" && url && <img className="evidence-image" src={url} alt="Patient-uploaded synthetic demonstration image" />}
    {item.modality === "audio" && url && <audio controls src={url}>Audio playback is unavailable.</audio>}
    {!url && item.file_available && <p>Loading private evidence…</p>}
    <small>Source: {JSON.stringify(item.source_provenance)}</small>
  </div>;
}

function NotificationPanel({ notifications }: { notifications: DemoNotification[] }) {
  return <section className="notifications" aria-live="polite">
    <h2>Live notifications</h2>
    {notifications.length === 0 ? <p className="subtle">Waiting for demo events…</p> : notifications.map((item) =>
      <div className="notification-item" key={`${item.id}-${item.event_id}`}>
        <strong>{item.event_type.replaceAll("_", " ")}</strong>
        <small>SIMULATED · {new Date(item.created_at).toLocaleTimeString()}</small>
      </div>)}
  </section>;
}

function StepLabel({ step, title }: { step: string; title: string }) {
  return <div className="step-label"><span>{step}</span><h1>{title}</h1></div>;
}

function message(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return error instanceof Error ? error.message : "Something went wrong. Please try again.";
}
