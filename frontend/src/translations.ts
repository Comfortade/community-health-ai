export type PatientLanguage = "en" | "pcm";

export const patientCopy = {
  en: {
    welcome: "How can we help you today?",
    question: "Tell us what's bothering you.",
    placeholder: "Describe how you feel...",
    continue: "Continue",
    choose: "Preferred language",
    intake: "Your concerns",
    progress: "Putting your information together",
    clarify: "A few more details",
    summary: "Your summary",
    facilities: "Care options",
    tracking: "Referral update",
  },
  pcm: {
    welcome: "How we fit help you today?",
    question: "Tell us wetin dey worry you.",
    placeholder: "Describe how you dey feel...",
    continue: "Continue",
    choose: "Your preferred language",
    intake: "Wetin dey worry you",
    progress: "We dey put your information together",
    clarify: "Small more details",
    summary: "Your summary",
    facilities: "Places to get care",
    tracking: "Referral update",
  },
} satisfies Record<PatientLanguage, Record<string, string>>;

// Nigerian Pidgin copy needs review by a native speaker before any public release.
