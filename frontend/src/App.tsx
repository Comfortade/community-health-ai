import { useEffect, useRef, useState, type FormEvent } from "react";
import { CircleMarker, MapContainer, Popup, TileLayer, useMapEvents } from "react-leaflet";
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
import { patientCopy } from "./translations";

type Language = "en" | "pcm";
type Login = { role: Role; token: string; language?: Language; patientId?: string; caseId?: string; complaint?: string; referralId?: string };

async function normalizeAudioForModels(file: File): Promise<File> {
  if (file.type === "audio/wav" || file.name.toLowerCase().endsWith(".wav")) return file;
  const context = new AudioContext();
  try {
    const decoded = await context.decodeAudioData(await file.arrayBuffer());
    const sampleRate = 16_000;
    const frameCount = Math.ceil(decoded.duration * sampleRate);
    const data = new DataView(new ArrayBuffer(44 + frameCount * 2));
    const writeText = (offset: number, value: string) => [...value].forEach((char, index) => data.setUint8(offset + index, char.charCodeAt(0)));
    writeText(0, "RIFF"); data.setUint32(4, 36 + frameCount * 2, true); writeText(8, "WAVEfmt ");
    data.setUint32(16, 16, true); data.setUint16(20, 1, true); data.setUint16(22, 1, true);
    data.setUint32(24, sampleRate, true); data.setUint32(28, sampleRate * 2, true);
    data.setUint16(32, 2, true); data.setUint16(34, 16, true); writeText(36, "data");
    data.setUint32(40, frameCount * 2, true);
    for (let index = 0; index < frameCount; index += 1) {
      const sourceIndex = Math.min(decoded.length - 1, Math.floor(index * decoded.sampleRate / sampleRate));
      let sample = 0;
      for (let channel = 0; channel < decoded.numberOfChannels; channel += 1) sample += decoded.getChannelData(channel)[sourceIndex] / decoded.numberOfChannels;
      const clamped = Math.max(-1, Math.min(1, sample));
      data.setInt16(44 + index * 2, clamped < 0 ? clamped * 32768 : clamped * 32767, true);
    }
    return new File([data.buffer], `${file.name}.wav`, { type: "audio/wav" });
  } finally { await context.close(); }
}

function readLogin(): Login | null {
  const token = sessionStorage.getItem("demo-token");
  const role = sessionStorage.getItem("demo-role") as Role | null;
  return token && role && role !== "patient" ? { token, role } : null;
}

export default function App() {
  const [login, setLogin] = useState<Login | null>(readLogin);
  const [checkingGuest, setCheckingGuest] = useState(() => readLogin() === null);
  const [role, setRole] = useState<Role>("patient");
  const [token, setToken] = useState("");
  const [inferenceMode, setInferenceMode] = useState<"local" | "mock" | "unavailable">("unavailable");
  useEffect(() => {
    if (!login) return;
    void new ApiClient(login.token).status().then((value) => setInferenceMode(value.inference_mode))
      .catch(() => setInferenceMode("unavailable"));
  }, [login]);
  useEffect(() => {
    if (login) { setCheckingGuest(false); return; }
    void new ApiClient("").currentGuestSession().then((session) => {
      setLogin({
        role: "patient", token: "", language: session.preferred_language, patientId: session.patient_id,
        caseId: session.case_id ?? undefined, complaint: session.complaint ?? undefined,
        referralId: session.referral_id ?? undefined,
      });
    }).catch(() => undefined).finally(() => setCheckingGuest(false));
  }, [login]);
  if (!login) {
    if (checkingGuest) return <main className="login-wrap" aria-live="polite">Checking your session…</main>;
    return (
      <LoginPage role={role} token={token} setRole={(next) => { setRole(next); setToken(""); }}
        setToken={setToken} onLogin={(next) => {
          sessionStorage.removeItem("notification-cursor");
          if (next.role !== "patient") {
            sessionStorage.setItem("demo-role", next.role);
            sessionStorage.setItem("demo-token", next.token);
          }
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
          <button className="quiet-button" onClick={async () => {
            if (login.role === "patient") await client.revokeGuestSession().catch(() => undefined);
            sessionStorage.clear(); setLogin(null);
          }}>Sign out</button>
        </div>
      </header>
      <div className="demo-banner" role="note">
        Demonstration mode · Synthetic information only · No real hospital is contacted · {inferenceMode === "local" ? "Local model inference" : inferenceMode === "mock" ? "Mock AI test mode" : "AI processing unavailable"}
      </div>
      {login.role === "patient" ? <PatientPortal client={client} token={login.token} initialLanguage={login.language ?? "en"} patientId={login.patientId ?? ""} initialCaseId={login.caseId} initialComplaint={login.complaint} initialReferralId={login.referralId} /> :
        <ProfessionalPortal client={client} role={login.role} token={login.token} />}
    </div>
  );
}

function LoginPage(props: {
  role: Role; token: string; setRole: (role: Role) => void; setToken: (token: string) => void;
  onLogin: (login: Login) => void;
}) {
  const [name, setName] = useState("");
  const [age, setAge] = useState("");
  const [language, setLanguage] = useState<Language>("en");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function continueToPortal() {
    if (props.role !== "patient") {
      if (!props.token.trim()) {
        setError("Enter a professional demo credential to continue.");
        return;
      }
      props.onLogin({ role: props.role, token: props.token.trim() });
      return;
    }
    if (!name.trim() || !age) {
      setError("Enter a name and choose an age range, or select “Prefer not to answer.”");
      return;
    }
    setBusy(true); setError("");
    try {
      const session = await new ApiClient("").createGuestSession(
        name.trim(), age === "prefer_not_to_answer" ? null : age, language,
      );
      props.onLogin({ role: "patient", token: "", language, patientId: session.patient_id });
    } catch (caught) { setError(message(caught)); }
    finally { setBusy(false); }
  }
  return (
    <main className="login-wrap">
      <div className="demo-banner">Demonstration mode · Synthetic information only</div>
      <section className="login-card" aria-labelledby="login-heading">
        <div className="brand large">CH<span>AI</span></div>
        <p className="eyebrow">COMMUNITY HEALTH · NIGERIA</p>
        <h1 id="login-heading">Welcome</h1>
        <p>Demonstration mode · Synthetic information only</p>
        {props.role === "patient" ? <>
          <label htmlFor="preferred-name">First name or preferred name (required)</label>
          <input id="preferred-name" value={name} maxLength={80} autoComplete="given-name"
            required aria-required="true" onChange={(event) => setName(event.target.value)} />
          <label htmlFor="age-group">Age range or preference (required)</label>
          <select id="age-group" value={age} required aria-required="true"
            onChange={(event) => setAge(event.target.value)}>
            <option value="">Choose an age range</option>
            <option value="prefer_not_to_answer">Prefer not to answer</option>
            <option value="child">Under 13</option>
            <option value="adolescent">13–17</option>
            <option value="age_18_29">18–29</option>
            <option value="age_30_39">30–39</option>
            <option value="age_40_49">40–49</option>
            <option value="age_50_59">50–59</option>
            <option value="age_60_69">60–69</option>
            <option value="age_70_plus">70 or older</option>
          </select>
          <label htmlFor="preferred-language">Preferred language</label>
          <select id="preferred-language" value={language} onChange={(event) => setLanguage(event.target.value as Language)}>
            <option value="en">English</option><option value="pcm">Nigerian Pidgin</option>
          </select>
          {error && <p className="error" role="alert">{error}</p>}
          <button className="primary full" disabled={busy} onClick={() => void continueToPortal()}>{busy ? "Starting…" : "Continue"}</button>
          <button className="quiet-button" onClick={() => props.setRole("clinician")}>Healthcare professional sign in</button>
        </> : <>
          <label htmlFor="role">Professional portal</label>
          <select id="role" value={props.role} onChange={(event) => props.setRole(event.target.value as Role)}>
            <option value="clinician">Healthcare professional · review</option>
            <option value="facility">Healthcare professional · facility</option>
          </select>
          <label htmlFor="token">Professional demo credential</label>
          <input id="token" type="password" autoComplete="off" required aria-required="true" value={props.token} onChange={(event) => props.setToken(event.target.value)} />
          {error && <p className="error" role="alert">{error}</p>}
          <button className="primary full" onClick={() => void continueToPortal()}>Continue</button>
          <button className="quiet-button" onClick={() => props.setRole("patient")}>Patient access</button>
        </>}
      </section>
    </main>
  );
}

function PatientPortal({ client, token, initialLanguage, patientId, initialCaseId, initialComplaint, initialReferralId }: { client: ApiClient; token: string; initialLanguage: Language; patientId: string; initialCaseId?: string; initialComplaint?: string; initialReferralId?: string }) {
  const [language] = useState<Language>(initialLanguage);
  const [page, setPage] = useState(initialReferralId ? "tracking" : initialCaseId ? "summary" : "intake");
  const [complaint, setComplaint] = useState(initialComplaint ?? "");
  const [transcriptCorrection, setTranscriptCorrection] = useState("");
  const [asrTranscript, setAsrTranscript] = useState("");
  const [audioEvidenceId, setAudioEvidenceId] = useState<string | null>(null);
  const [textEvidenceId, setTextEvidenceId] = useState<string | null>(null);
  const [uploadedEvidenceIds, setUploadedEvidenceIds] = useState<Array<{ id: string; modality: "audio" | "image" }>>([]);
  const [correctionEvidenceId, setCorrectionEvidenceId] = useState<string | null>(null);
  const [bodyEvidenceId, setBodyEvidenceId] = useState<string | null>(null);
  const [uploads, setUploads] = useState<File[]>([]);
  const [bodyRegions, setBodyRegions] = useState<string[]>([]);
  const [caseId, setCaseId] = useState<string | null>(initialCaseId ?? null);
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
  const [syntheticLocation, setSyntheticLocation] = useState(false);
  const [latitude, setLatitude] = useState("");
  const [longitude, setLongitude] = useState("");
  const [locationError, setLocationError] = useState("");
  const t = patientCopy[language];

  useEffect(() => {
    if (!initialCaseId) return;
    void client.assessment(initialCaseId).then(setAssessment).catch((caught) => setError(message(caught)));
    if (initialReferralId) void client.referral(initialReferralId).then(setReferral).catch((caught) => setError(message(caught)));
  }, [client, initialCaseId, initialReferralId]);
  const clarificationQuestions = workflow?.clarification_questions ?? [];

  function questionConcept(question: string): string {
    const value = question.toLowerCase();
    if (value.includes("body") || value.includes("where") || value.includes("location")) return "body_location";
    if (value.includes("happen") || value.includes("cause") || value.includes("before")) return "mechanism";
    if (value.includes("when") || value.includes("begin") || value.includes("start")) return "onset";
    if (value.includes("how long") || value.includes("duration")) return "duration";
    return "other_reported_detail";
  }

  async function submitIntake() {
    setBusy(true); setError("");
    try {
      let activeCaseId = caseId;
      let audioId = audioEvidenceId;
      if (!activeCaseId) {
        if (!complaint.trim() && uploads.length === 0 && bodyRegions.length === 0) {
          throw new Error("Tell us what is bothering you, record audio, select a photo, or choose a body area.");
        }
        const intakeText = complaint.trim() || "Patient provided audio, photo or body-region evidence.";
        const created = await client.createCase(patientId, intakeText, language);
        activeCaseId = created.id;
        setCaseId(created.id);
        if (complaint.trim()) {
          const text = await client.addTextEvidence(created.id, complaint.trim());
          setTextEvidenceId(text.id);
        }
        const evidenceIds: Array<{ id: string; modality: "audio" | "image" }> = [];
        for (const file of uploads) {
          const modality = file.type.startsWith("audio/") ? "audio" : "image";
          const original = await client.addUpload(created.id, file, modality);
          evidenceIds.push({ id: original.id, modality });
          if (modality === "audio") {
            try {
              const normalized = await normalizeAudioForModels(file);
              if (normalized !== file) {
                const modelInput = await client.addUpload(created.id, normalized, "audio");
                evidenceIds.push({ id: modelInput.id, modality: "audio" });
                audioId = modelInput.id;
              } else audioId = original.id;
            } catch {
              audioId = original.id;
            }
          }
        }
        setAudioEvidenceId(audioId);
        setUploadedEvidenceIds(evidenceIds);
      }
      if (audioId && !asrTranscript) {
        const recognized = await client.transcribe(activeCaseId, audioId);
        setAsrTranscript(recognized.transcript);
        setTranscriptCorrection(recognized.transcript);
        setNotice(recognized.inference === "mock"
          ? "Mock transcript for automated testing. Review or correct it before continuing."
          : "Local speech transcript ready. Review it and correct any mistakes before continuing.");
        return;
      }
      const observations: unknown[] = [];
      if (complaint.trim()) observations.push({
        evidence_id: textEvidenceId ?? activeCaseId, modality: "text", observation_type: "patient_reported",
        value: complaint.trim(), normalized_concept: "patient_reported", state: "positive",
        supporting_source: complaint.trim(), model_identifier: "patient-entered",
        model_revision: "ui-demo-v1", verification_state: "patient_confirmed",
        limitations: ["Original wording is retained as patient-reported evidence."],
      });
      if (transcriptCorrection.trim()) {
        if (audioId) {
          let correctionId = correctionEvidenceId;
          if (!correctionId) {
            correctionId = (await client.addTextEvidence(activeCaseId, transcriptCorrection.trim())).id;
            setCorrectionEvidenceId(correctionId);
          }
          observations.push({
          evidence_id: correctionId, modality: "text", observation_type: "patient_corrected_transcript",
          value: transcriptCorrection.trim(), normalized_concept: "patient_corrected_transcript",
          state: "positive", supporting_source: transcriptCorrection.trim(),
          model_identifier: "patient-entered", model_revision: "ui-demo-v1",
          verification_state: "patient_confirmed",
          limitations: ["Patient confirmed or corrected the retained local ASR transcript."],
          });
        }
      }
      if (bodyRegions.length) {
        let evidenceId = bodyEvidenceId;
        if (!evidenceId) {
          evidenceId = (await client.addTextEvidence(activeCaseId, `Patient-selected body regions: ${bodyRegions.join(", ")}`)).id;
          setBodyEvidenceId(evidenceId);
        }
        observations.push({
          evidence_id: evidenceId, modality: "text", observation_type: "patient_reported_body_region",
          value: bodyRegions.join(", "), normalized_concept: "body_location", state: "positive",
          supporting_source: "Patient-selected body regions", model_identifier: "patient-entered",
          model_revision: "guest-intake-v1", verification_state: "patient_confirmed",
          limitations: ["Patient-selected location; not a clinical finding."],
        });
      }
      if (!observations.length) {
        const imageEvidence = uploadedEvidenceIds.find((item) => item.modality === "image");
        if (imageEvidence) observations.push({
          evidence_id: imageEvidence.id, modality: "image", observation_type: "image_processing_requested",
          value: "Patient supplied a photograph for local visual evidence extraction.",
          normalized_concept: "image_processing", state: "unknown",
          supporting_source: "Patient uploaded photograph", model_identifier: "processing-request",
          model_revision: "local-workflow-v1", limitations: ["Awaiting local visual evidence extraction."],
        });
      }
      const result = await client.process(activeCaseId, observations);
      setWorkflow(result);
      setPage("progress");
      const data = await client.assessment(activeCaseId);
      setAssessment(data);
      setPage(result.status === "awaiting_clarification" ? "clarification" : "summary");
    } catch (caught) {
      setError(message(caught));
    } finally { setBusy(false); }
  }

  async function submitClarification(event: FormEvent) {
    event.preventDefault();
    if (!caseId) return;
    setBusy(true); setError("");
    try {
      const observations: unknown[] = [];
      for (const [index, answer] of answers.entries()) {
        if (!answer.trim()) continue;
        const evidence = await client.addTextEvidence(caseId, answer.trim());
        observations.push({
          evidence_id: evidence.id, modality: "text", observation_type: "patient_clarification",
          value: answer.trim(), normalized_concept: questionConcept(clarificationQuestions[index] ?? ""), state: "positive",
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
      setPage(result.status === "awaiting_clarification" ? "clarification" : "summary");
    } catch (caught) { setError(message(caught)); }
    finally { setBusy(false); }
  }

  async function findFacilities() {
    if (!caseId) return;
    setBusy(true); setError("");
    try {
      const lat = Number(latitude), lon = Number(longitude);
      if (!Number.isFinite(lat) || !Number.isFinite(lon) || lat < -90 || lat > 90 || lon < -180 || lon > 180) {
        throw new Error("Enter a valid latitude and longitude, use your location, or select a point on the map.");
      }
      await client.saveConsent(caseId, lat, lon, syntheticLocation);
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

      {page === "intake" && <section className="panel form-panel">
        <p className="step-progress" aria-label="Step 1 of 5">Step 1 of 5</p>
        <h1>{t.welcome}</h1>
        <label htmlFor="complaint">{t.question}</label>
        <textarea id="complaint" rows={6} value={complaint} maxLength={10000}
          onChange={(event) => setComplaint(event.target.value)} placeholder={t.placeholder} />
        <details id="body-selector" className="body-selector">
          <summary>Show where you feel it (optional)</summary>
          <p>Select any areas that apply. You can skip this.</p>
          <div className="body-illustrations">
            <figure>
              <svg viewBox="0 0 120 240" role="img" aria-label="Original front view of a human body">
                <circle cx="60" cy="25" r="17" />
                <path d="M52 42h16v14H52zM39 57l-10 9-12 48 12 5 13-36v46l-8 18 8 7 8-13h20l8 13 8-7-8-18V83l13 36 12-5-12-48-10-9z" />
                <path d="M42 151 36 182l-5 46 14 2 10-47 5-27zm36 0 6 31 5 46-14 2-10-47-5-34z" />
                <path d="m31 230-2 7h17l1-7m39 0 1 7h17l-2-7" />
              </svg>
              <figcaption>Front</figcaption>
            </figure>
            <figure>
              <svg viewBox="0 0 120 240" role="img" aria-label="Original back view of a human body">
                <circle cx="60" cy="25" r="17" />
                <path d="M52 42h16v14H52zM39 57 28 66l-12 48 13 5 13-36v46l-8 18 8 7 8-13h20l8 13 8-7-8-18V83l13 36 12-5-12-48-11-9z" />
                <path d="M42 151 36 182l-5 46 14 2 10-47 5-27zm36 0 6 31 5 46-14 2-10-47-5-34z" />
                <path d="m31 230-2 7h17l1-7m39 0 1 7h17l-2-7M60 59v82m-19-65 19 8 19-8" />
              </svg>
              <figcaption>Back</figcaption>
            </figure>
          </div>
          <fieldset><legend>Front of body</legend>
            {[
              "Head", "Face", "Neck", "Left shoulder", "Right shoulder", "Chest", "Abdomen",
              "Left arm", "Right arm", "Left elbow", "Right elbow", "Left wrist", "Right wrist",
              "Left hand", "Right hand", "Pelvis", "Left hip", "Right hip", "Left thigh", "Right thigh",
              "Left knee", "Right knee", "Left lower leg", "Right lower leg", "Left ankle", "Right ankle",
              "Left foot", "Right foot",
            ].map((region) => <label className="region-option" key={region}><input type="checkbox" checked={bodyRegions.includes(region)}
              onChange={(event) => setBodyRegions((current) => event.target.checked ? [...current, region] : current.filter((item) => item !== region))} />{region}</label>)}
          </fieldset>
          <fieldset><legend>Back of body</legend>
            {["Upper back", "Lower back", "Left shoulder blade", "Right shoulder blade"].map((region) =>
              <label className="region-option" key={region}><input type="checkbox" checked={bodyRegions.includes(region)}
                onChange={(event) => setBodyRegions((current) => event.target.checked ? [...current, region] : current.filter((item) => item !== region))} />{region}</label>)}
          </fieldset>
        </details>
        <AudioRecorder onRecorded={(file) => setUploads((current) => [...current, file])} />
        <div className="media-actions">
          <label className="secondary file-action" htmlFor="camera-photo">Take a photo</label>
          <input className="visually-hidden" id="camera-photo" type="file" accept="image/*" capture="environment"
            onChange={(event) => setUploads((current) => [...current, ...Array.from(event.target.files ?? [])])} />
          <label className="secondary file-action" htmlFor="choose-media">Choose photo or audio</label>
          <input className="visually-hidden" id="choose-media" type="file" multiple
            accept="image/jpeg,image/png,image/webp,audio/wav,audio/mp4,audio/x-m4a,audio/webm,audio/ogg,audio/mpeg,audio/flac"
            onChange={(event) => setUploads((current) => [...current, ...Array.from(event.target.files ?? [])])} />
        </div>
        {uploads.length > 0 && <ul className="upload-list">{uploads.map((file, index) => <li key={`${file.name}-${index}`}>
          {file.type.startsWith("image/") && <ImagePreview file={file} index={index} />}
          {file.name} <button type="button" className="text-button" onClick={() => setUploads((current) => current.filter((_, i) => i !== index))}>Remove</button>
        </li>)}</ul>}
        {uploads.some((file) => file.type.startsWith("audio/")) && <label htmlFor="transcript-correction">
          {asrTranscript ? "Review and correct the transcript" : "Transcript correction"}
          <textarea id="transcript-correction" rows={3} value={transcriptCorrection}
            onChange={(event) => setTranscriptCorrection(event.target.value)}
            placeholder={asrTranscript || "Your transcript will appear here after local speech recognition."} />
        </label>}
        <button className="primary" disabled={busy || (!complaint.trim() && uploads.length === 0 && bodyRegions.length === 0)}
          onClick={() => void submitIntake()}>
          {busy ? "Processing…" : asrTranscript ? "Confirm transcript and continue" : t.continue}
        </button>
      </section>}

      {page === "progress" && <section className="panel progress-panel" aria-live="polite">
        <div className="spinner" aria-hidden="true" /><StepLabel step="02" title={t.progress} />
        <p>We are reviewing the information you shared. This may take a little while.</p>
      </section>}

      {page === "clarification" && <section className="panel form-panel">
        <StepLabel step="03" title={t.clarify} />
        <p>These details help organize your report. Skip any question you cannot answer.</p>
        <form onSubmit={(event) => void submitClarification(event)}>
          {clarificationQuestions.map((question, index) => <label key={`${question}-${index}`}>{question}
              <input value={answers[index] ?? ""} onChange={(event) => setAnswers((current) => {
                const updated = [...current]; updated[index] = event.target.value; return updated;
              })} />
            </label>)}
          <p className="subtle">You can correct these answers later. They remain patient-provided statements.</p>
          <button type="button" className="text-button" onClick={() => setPage("intake")}>Edit your earlier information</button>
          <button className="primary" disabled={busy}>{busy ? "Saving…" : "Save clarification"}</button>
        </form>
      </section>}

      {page === "summary" && <section className="panel">
        <StepLabel step="04" title={t.summary} />
        <div className="notice-box"><strong>Clinical urgency: Unassessed</strong>
          <p>A healthcare professional must review this case. This app has not made a clinical decision.</p></div>
        <h2>Your concerns</h2><blockquote>{complaint || transcriptCorrection || "You shared an audio or photo."}</blockquote>
        <h2>What we understood</h2>
        {Array.isArray(assessment?.reported_symptoms) && assessment.reported_symptoms.length > 0 ?
          <ul>{assessment.reported_symptoms.map((item, index) => {
            const value = item && typeof item === "object" && "value" in item ? String(item.value) : "";
            return <li key={index}>{value}</li>;
          })}</ul> : <p>Patient-provided details are still being collected.</p>}
        {answers.some((answer) => answer.trim()) && <><h2>Additional information</h2>
          <ul>{answers.map((answer, index) => answer.trim() && <li key={index}>{answer}</li>)}</ul></>}
        {(uploads.some((file) => file.type.startsWith("image/")) || (Array.isArray(assessment?.multimodal_observations) && assessment.multimodal_observations.some((item) => item && typeof item === "object" && "modality" in item && item.modality === "image"))) && <><h2>Photo observations</h2>
          {Array.isArray(assessment?.multimodal_observations) && assessment.multimodal_observations.some((item) => item && typeof item === "object" && "modality" in item && item.modality === "image") ?
            <><p>These are provisional visible observations, not a diagnosis:</p><ul>{assessment.multimodal_observations.filter((item) => item && typeof item === "object" && "modality" in item && item.modality === "image").map((item, index) => <li key={index}>{"value" in item ? String(item.value) : "Visible observation"}</li>)}</ul></> :
            <p>No visual observations were produced. The photo does not confirm a diagnosis or show internal injuries.</p>}
        </>}
        <p className="subtle">This is not a diagnosis. A healthcare professional must review your information. Urgency has not been assessed.</p>
        <h2>Next steps</h2><p>You can choose to share this summary with a demonstration facility for a simulated referral.</p>
        <button className="text-button" onClick={() => setPage("intake")}>Edit your information</button>
        <div className="consent-box">
          <label className="checkbox-label"><input type="checkbox" checked={shareDetails}
            onChange={(event) => setShareDetails(event.target.checked)} />
            I consent to sharing this case with a selected demonstration facility.</label>
          <label className="checkbox-label"><input type="checkbox" checked={shareLocation}
            onChange={(event) => setShareLocation(event.target.checked)} />
            I consent to using this location for nearby facility matching.</label>
        </div>
        <fieldset className="location-controls"><legend>Choose a location</legend>
          <button type="button" className="secondary" onClick={() => {
            setLocationError("");
            if (!navigator.geolocation) { setLocationError("Location is unavailable in this browser."); return; }
            navigator.geolocation.getCurrentPosition((position) => {
              setLatitude(position.coords.latitude.toFixed(6)); setLongitude(position.coords.longitude.toFixed(6));
            }, () => setLocationError("Location permission was denied or unavailable. Enter a location or select it on the map."),
            { enableHighAccuracy: false, timeout: 10000, maximumAge: 60000 });
          }}>Use my location</button>
          <div className="coordinate-fields">
            <label>Latitude<input inputMode="decimal" value={latitude} onChange={(event) => setLatitude(event.target.value)} /></label>
            <label>Longitude<input inputMode="decimal" value={longitude} onChange={(event) => setLongitude(event.target.value)} /></label>
          </div>
          <p>Select a point on the map to use it:</p>
          <LocationPicker latitude={latitude === "" ? null : Number(latitude)} longitude={longitude === "" ? null : Number(longitude)}
            onPick={(lat, lon) => { setLatitude(lat.toFixed(6)); setLongitude(lon.toFixed(6)); }} />
          <label className="checkbox-label"><input type="checkbox" checked={syntheticLocation}
            onChange={(event) => setSyntheticLocation(event.target.checked)} />
            This is a synthetic demonstration location.</label>
          {locationError && <p role="alert" className="error">{locationError}</p>}
        </fieldset>
        <button className="primary" onClick={() => void findFacilities()}
          disabled={busy || !shareDetails || !shareLocation || !latitude || !longitude}>
          {busy ? "Finding demo facilities…" : "Find a demonstration facility"}
        </button>
      </section>}

      {page === "facilities" && <section className="panel">
        <StepLabel step="05" title={t.facilities} />
        <p>Facilities are matched to the location you selected. Availability and capabilities may be unknown.</p>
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
          <button className="primary" onClick={() => void referTo(facility)}
            disabled={busy || !["immediate", "urgent"].includes(String(assessment?.clinical_urgency))}>
            Create simulated referral
          </button>
        </article>)}
        {!(["immediate", "urgent"].includes(String(assessment?.clinical_urgency))) && <div className="notice-box">
          <p>A healthcare professional must confirm urgent or immediate urgency before a simulated referral can be requested. You do not need to wait for an online response to seek care.</p>
          <button className="secondary" onClick={() => caseId && void client.assessment(caseId).then(setAssessment).catch((caught) => setError(message(caught)))}>
            Refresh professional review
          </button>
        </div>}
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

function ImagePreview({ file, index }: { file: File; index: number }) {
  const [url, setUrl] = useState("");
  useEffect(() => {
    const objectUrl = URL.createObjectURL(file);
    setUrl(objectUrl);
    return () => URL.revokeObjectURL(objectUrl);
  }, [file]);
  return url ? <img className="upload-preview" src={url} alt={`Selected photo ${index + 1}`} /> : null;
}

function AudioRecorder({ onRecorded }: { onRecorded: (file: File) => void }) {
  const [active, setActive] = useState(false);
  const [error, setError] = useState("");
  const [duration, setDuration] = useState(0);
  const [recordingUrl, setRecordingUrl] = useState("");
  const recorder = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);
  const streamRef = useRef<MediaStream | null>(null);
  const startedAt = useRef(0);
  async function start() {
    setError("");
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setError("Audio recording is unavailable here. You can choose an audio file instead.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const mimeType = ["audio/mp4", "audio/webm;codecs=opus", "audio/ogg;codecs=opus"]
        .find((candidate) => MediaRecorder.isTypeSupported(candidate));
      const media = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
      const extension = media.mimeType.includes("mp4") ? "m4a" : media.mimeType.includes("ogg") ? "ogg" : "webm";
      recorder.current = media; chunks.current = [];
      media.ondataavailable = (event) => { if (event.data.size) chunks.current.push(event.data); };
      media.onstop = () => {
        const file = new File(chunks.current, `recording.${extension}`, { type: media.mimeType || "application/octet-stream" });
        onRecorded(file); setRecordingUrl(URL.createObjectURL(file));
        stream.getTracks().forEach((track) => track.stop()); streamRef.current = null; setActive(false);
      };
      media.start(); startedAt.current = Date.now(); setDuration(0); setActive(true);
    } catch { streamRef.current?.getTracks().forEach((track) => track.stop()); streamRef.current = null; setError("Microphone access was unavailable or denied. You can choose an audio file instead."); }
  }
  useEffect(() => {
    if (!active) return;
    const timer = window.setInterval(() => setDuration(Math.floor((Date.now() - startedAt.current) / 1000)), 250);
    return () => window.clearInterval(timer);
  }, [active]);
  useEffect(() => () => {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    if (recordingUrl) URL.revokeObjectURL(recordingUrl);
  }, [recordingUrl]);
  return <div className="record-row">
    <button className="secondary" type="button" onClick={() => active ? recorder.current?.stop() : void start()}>
      {active ? "Stop recording" : "Record audio"}
    </button>
    {active && <span aria-live="polite">Recording · {Math.floor(duration / 60)}:{String(duration % 60).padStart(2, "0")}</span>}
    {recordingUrl && <audio controls src={recordingUrl} aria-label="Recorded audio preview" />}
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

function LocationPicker(props: { latitude: number | null; longitude: number | null; onPick: (latitude: number, longitude: number) => void }) {
  function ClickToPick() {
    useMapEvents({ click: (event) => props.onPick(event.latlng.lat, event.latlng.lng) });
    return null;
  }
  const selected = props.latitude !== null && props.longitude !== null;
  return <div className="map-wrap location-picker" aria-label="Select a facility search location on the map">
    <MapContainer center={[9.08, 8.67]} zoom={5} scrollWheelZoom={false}>
      <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
      <ClickToPick />
      {selected && <CircleMarker center={[props.latitude as number, props.longitude as number]} radius={9}
        pathOptions={{ color: "#176b55", fillOpacity: 0.9 }} />}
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
