// Guruvu front end: record, ask, hear the answer.
const state = {
  lang: "te-IN",
  sessionId: null,
  chapterId: null,
  recorder: null,
  chunks: [],
  audio: null,
};

// A shared live link carries its access key as ?key=...; keep it for the
// session so every ask, upload and delete can present it.
const accessKey = (() => {
  const fromUrl = new URLSearchParams(location.search).get("key");
  if (fromUrl) {
    try { sessionStorage.setItem("guruvuKey", fromUrl); } catch {}
    return fromUrl;
  }
  try { return sessionStorage.getItem("guruvuKey") || ""; } catch { return ""; }
})();

function keyHeaders(extra = {}) {
  return accessKey ? { ...extra, "X-Guruvu-Key": accessKey } : extra;
}

const $ = (id) => document.getElementById(id);
const mic = $("mic");
const micHint = $("micHint");
const banner = $("banner");
const thinking = $("thinking");
const answerCard = $("answerCard");
const answerText = $("answerText");
const transcript = $("transcript");
const transcriptText = $("transcriptText");
const timings = $("timings");
const audioBar = $("audioBar");
const player = new Audio();

function showBanner(message, isError = false) {
  banner.textContent = message;
  banner.classList.toggle("error", isError);
  banner.classList.remove("hidden");
}
function hideBanner() {
  banner.classList.add("hidden");
}

async function health() {
  try {
    const res = await fetch("/api/health");
    const data = await res.json();
    const drop = $("drop");
    if (data.mock) {
      $("mode").textContent = "offline demo · no Sarvam calls";
      mic.disabled = true;
      micHint.textContent = "Microphone needs a Sarvam key · type to try";
      $("pdf").disabled = true;
      drop.classList.add("disabled");
      drop.setAttribute("aria-disabled", "true");
      drop.querySelector("strong").textContent = "PDF parsing needs live mode";
      drop.querySelector("span").textContent = "No file is sent in the offline demo.";
      showBanner(
        "Offline demo: no Sarvam API calls. Tap the Telugu photosynthesis sample for saved Bulbul audio; other typed questions get text-only replies. Microphone and PDF parsing need a key."
      );
    } else {
      if (data.guard && data.guard.secret_set && !accessKey) {
        showBanner("This live demo needs its access link. Open the link you were given, which carries the key.", true);
      }
      $("mode").textContent = `${data.models.chat} · ${data.models.text_to_speech} · ${data.models.speech_to_text}`;
      mic.disabled = false;
      micHint.textContent = "Tap to speak";
      $("pdf").disabled = false;
      drop.classList.remove("disabled");
      drop.removeAttribute("aria-disabled");
      drop.querySelector("strong").textContent = "Drop a chapter PDF";
      drop.querySelector("span").textContent = "Sarvam Vision reads it, then Guruvu teaches from it";
      hideBanner();
    }
  } catch {
    $("mode").textContent = "server not reachable";
  }
}

function clearAudio() {
  player.pause();
  player.removeAttribute("src");
  player.load();
  if (state.audio) URL.revokeObjectURL(state.audio);
  state.audio = null;
  audioBar.classList.remove("playing");
}

function playAudio(base64) {
  clearAudio();
  if (!base64) return;
  const bytes = atob(base64);
  const buffer = new Uint8Array(bytes.length);
  for (let i = 0; i < bytes.length; i++) buffer[i] = bytes.charCodeAt(i);
  const blob = new Blob([buffer], { type: "audio/wav" });
  state.audio = URL.createObjectURL(blob);
  player.src = state.audio;
  player.play().catch(() => {});
}

player.addEventListener("play", () => audioBar.classList.add("playing"));
player.addEventListener("ended", () => audioBar.classList.remove("playing"));
player.addEventListener("pause", () => audioBar.classList.remove("playing"));

function hideSamples() {
  $("samples").classList.add("hidden");
}

function renderResult(data) {
  hideSamples();
  if (data.transcript) {
    transcriptText.textContent = data.transcript;
    transcript.classList.remove("hidden");
  }
  answerText.textContent = data.answer || "";
  answerCard.classList.remove("hidden");
  const parts = [];
  if (data.timings?.stt_ms) parts.push(`heard in ${(data.timings.stt_ms / 1000).toFixed(1)}s`);
  if (data.timings?.llm_ms) parts.push(`thought ${(data.timings.llm_ms / 1000).toFixed(1)}s`);
  if (data.timings?.tts_ms) parts.push(`spoke in ${(data.timings.tts_ms / 1000).toFixed(1)}s`);
  timings.textContent = parts.join(" · ");
  if (data.chapter) {
    $("chapterStatus").textContent = `Teaching from “${data.chapter.title}”`;
    $("chapterStatus").classList.remove("hidden");
  }
  if (data.audio) {
    $("replay").classList.remove("hidden");
    audioBar.classList.remove("hidden");
    playAudio(data.audio);
  } else {
    clearAudio();
    $("replay").classList.add("hidden");
    audioBar.classList.add("hidden");
  }
  if (data.notice) showBanner(data.notice);
}

async function handleError(res) {
  let payload = {};
  try {
    payload = await res.json();
  } catch {}
  if (res.status === 402) {
    showBanner(payload.message || "No Sarvam credits on this key.", true);
  } else {
    const detail = payload.detail || payload.message || payload.sarvam?.message || `Request failed (${res.status})`;
    showBanner(detail, true);
  }
}

async function askWithAudio(blob) {
  const form = new FormData();
  form.append("audio", blob, "clip.webm");
  form.append("language", state.lang);
  if (state.sessionId) form.append("session_id", state.sessionId);
  if (state.chapterId) form.append("chapter_id", state.chapterId);

  thinking.classList.remove("hidden");
  try {
    const res = await fetch("/api/ask", { method: "POST", body: form, headers: keyHeaders() });
    if (!res.ok) return handleError(res);
    const data = await res.json();
    state.sessionId = data.session_id;
    renderResult(data);
  } catch (err) {
    showBanner("Could not reach the tutor. Is the server running?", true);
  } finally {
    thinking.classList.add("hidden");
  }
}

async function askWithText(question) {
  thinking.classList.remove("hidden");
  try {
    const res = await fetch("/api/ask-text", {
      method: "POST",
      headers: keyHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        question,
        language: state.lang,
        session_id: state.sessionId,
        chapter_id: state.chapterId,
      }),
    });
    if (!res.ok) return handleError(res);
    const data = await res.json();
    state.sessionId = data.session_id;
    renderResult(data);
  } catch {
    showBanner("Could not reach the tutor. Is the server running?", true);
  } finally {
    thinking.classList.add("hidden");
  }
}

async function startRecording() {
  if (!navigator.mediaDevices?.getUserMedia) {
    showBanner("This browser cannot record audio. Use Chrome or Edge, or type the question.", true);
    return;
  }
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const mime = MediaRecorder.isTypeSupported("audio/webm") ? "audio/webm" : "";
    state.recorder = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
    state.chunks = [];
    state.recorder.ondataavailable = (event) => event.data.size && state.chunks.push(event.data);
    state.recorder.onstop = async () => {
      stream.getTracks().forEach((track) => track.stop());
      const blob = new Blob(state.chunks, { type: "audio/webm" });
      mic.classList.remove("recording", "busy");
      micHint.textContent = "Tap to speak";
      if (blob.size > 1000) {
        mic.classList.add("busy");
        await askWithAudio(blob);
        mic.classList.remove("busy");
      } else {
        showBanner("That was too short. Hold the button and speak.", true);
      }
    };
    state.recorder.start();
    mic.classList.add("recording");
    micHint.textContent = "Listening… tap to stop";
    hideBanner();
  } catch (err) {
    showBanner("Microphone permission is needed. Allow it, or type the question.", true);
  }
}

mic.addEventListener("click", () => {
  if (state.recorder && state.recorder.state === "recording") {
    state.recorder.stop();
  } else {
    startRecording();
  }
});

$("typeForm").addEventListener("submit", (event) => {
  event.preventDefault();
  const input = $("question");
  const question = input.value.trim();
  if (!question) return;
  input.value = "";
  askWithText(question);
});

$("replay").addEventListener("click", () => {
  if (state.audio) {
    player.currentTime = 0;
    player.play().catch(() => {});
  }
});

// The three starter questions follow the lesson language, so a Hindi page
// does not offer Telugu questions.
const SAMPLE_KEYS = { "te-IN": "te", "hi-IN": "hi", "en-IN": "en" };

function paintSamples() {
  const key = SAMPLE_KEYS[state.lang] || "te";
  document.querySelectorAll("#samples .sample").forEach((chip) => {
    const text = chip.dataset[key] || chip.dataset.te;
    chip.textContent = text;
    chip.dataset.q = text;
  });
}

document.querySelectorAll("#samples .sample").forEach((chip) => {
  chip.addEventListener("click", () => askWithText(chip.dataset.q));
});
paintSamples();

document.querySelectorAll(".lang").forEach((button) => {
  button.addEventListener("click", () => {
    document.querySelectorAll(".lang").forEach((b) => b.classList.remove("active"));
    button.classList.add("active");
    state.lang = button.dataset.lang;
    state.sessionId = null;
    paintSamples();
    hideBanner();
  });
});

async function uploadChapter(file) {
  if ($("pdf").disabled) {
    showBanner("PDF chapter parsing needs live mode. No file was sent.", true);
    return;
  }
  const form = new FormData();
  form.append("file", file);
  form.append("language", state.lang);
  const status = $("chapterStatus");
  status.textContent = "Sarvam Vision is reading the chapter… this can take a minute.";
  status.classList.remove("hidden");
  try {
    const res = await fetch("/api/chapter", { method: "POST", body: form, headers: keyHeaders() });
    if (!res.ok) {
      await handleError(res);
      status.classList.add("hidden");
      return;
    }
    const data = await res.json();
    state.chapterId = data.chapter.id;
    const passages = data.chapter.chunks === 1 ? "1 passage" : `${data.chapter.chunks} passages`;
  status.textContent = `Loaded “${data.chapter.title}” · ${data.chapter.pages} pages · ${passages}`;
    await loadChapters();
  } catch {
    showBanner("Upload failed. Is the server running?", true);
    status.classList.add("hidden");
  }
}

async function loadChapters() {
  const res = await fetch("/api/chapters");
  const data = await res.json();
  const list = $("chapterList");
  list.innerHTML = "";
  data.chapters.forEach((chapter) => {
    const li = document.createElement("li");
    if (chapter.id === state.chapterId) li.classList.add("active");
    const details = document.createElement("div");
    const title = document.createElement("div");
    title.textContent = chapter.title;
    const meta = document.createElement("div");
    const passages = chapter.chunks === 1 ? "1 passage" : `${chapter.chunks} passages`;
    meta.className = "meta";
    meta.textContent = `${chapter.pages} pages · ${passages}`;
    details.append(title, meta);
    li.append(details);
    const remove = document.createElement("button");
    remove.textContent = "×";
    remove.title = "Remove chapter";
    remove.addEventListener("click", async (event) => {
      event.stopPropagation();
      await fetch(`/api/chapter/${chapter.id}`, { method: "DELETE", headers: keyHeaders() });
      if (state.chapterId === chapter.id) state.chapterId = null;
      await loadChapters();
    });
    li.appendChild(remove);
    li.addEventListener("click", () => {
      state.chapterId = chapter.id;
      $("chapterStatus").textContent = `Teaching from “${chapter.title}”`;
      $("chapterStatus").classList.remove("hidden");
      loadChapters();
    });
    list.appendChild(li);
  });
}

const drop = $("drop");
$("pdf").addEventListener("change", (event) => {
  if (event.target.files[0]) uploadChapter(event.target.files[0]);
});
["dragover", "dragleave", "drop"].forEach((name) => {
  drop.addEventListener(name, (event) => {
    event.preventDefault();
    drop.classList.toggle("over", name === "dragover");
    if (name === "drop" && event.dataTransfer.files[0]) uploadChapter(event.dataTransfer.files[0]);
  });
});

// ---- Check yourself: a quiz built from the loaded chapter -------------------
const quiz = { id: null, questions: [], index: 0, answers: {}, score: 0, results: {} };
const quizCard = $("quizCard");

function quizReset() {
  quiz.id = null;
  quiz.questions = [];
  quiz.index = 0;
  quiz.answers = {};
  quiz.score = 0;
  quiz.results = {};
  $("quizReview").classList.add("hidden");
  $("quizReview").innerHTML = "";
  $("quizPractice").classList.add("hidden");
  $("quizPrompt").textContent = "";
  $("quizOptions").innerHTML = "";
  $("quizWhy").classList.add("hidden");
  $("quizNext").classList.add("hidden");
  $("quizAgain").classList.add("hidden");
  $("quizScore").textContent = "";
  $("quizCount").textContent = "";
}

function closeQuiz() {
  quizCard.classList.add("hidden");
  quizReset();
}

async function startQuiz() {
  if (!state.chapterId) {
    showBanner("Load a chapter first, or tap the sample chapter button.", true);
    return;
  }
  quizReset();
  quizCard.classList.remove("hidden");
  $("quizPrompt").textContent = "Building questions from the chapter…";
  try {
    const res = await fetch("/api/quiz", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chapter_id: state.chapterId, count: 4 }),
    });
    if (!res.ok) {
      await handleError(res);
      closeQuiz();
      return;
    }
    const data = await res.json();
    quiz.id = data.quiz_id;
    quiz.questions = data.questions || [];
    showQuestion();
  } catch {
    showBanner("Could not reach the tutor. Is the server running?", true);
    closeQuiz();
  }
}

function showQuestion() {
  const question = quiz.questions[quiz.index];
  if (!question) return;
  $("quizCount").textContent = `Question ${quiz.index + 1} of ${quiz.questions.length}`;
  $("quizPrompt").textContent = question.prompt;
  $("quizWhy").classList.add("hidden");
  $("quizNext").classList.add("hidden");
  const box = $("quizOptions");
  box.innerHTML = "";
  question.options.forEach((option, index) => {
    const button = document.createElement("button");
    button.className = "opt";
    button.textContent = option;
    button.addEventListener("click", () => answerQuestion(index));
    box.appendChild(button);
  });
}

async function answerQuestion(choice) {
  const question = quiz.questions[quiz.index];
  if (quiz.answers[question.id] !== undefined) return;
  quiz.answers[question.id] = choice;
  const buttons = [...$("quizOptions").children];
  buttons.forEach((button) => (button.disabled = true));
  try {
    const res = await fetch("/api/quiz/grade", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quiz_id: quiz.id, answers: quiz.answers }),
    });
    if (!res.ok) {
      await handleError(res);
      return;
    }
    const data = await res.json();
    const result = data.results.find((row) => row.id === question.id);
    buttons.forEach((button, index) => {
      if (index === result.correct_index) button.classList.add("correct");
      else if (index === choice) button.classList.add("wrong");
    });
    quiz.score = data.score;
    (data.results || []).forEach((row) => (quiz.results[row.id] = row));
    $("quizWhy").textContent = result.correct
      ? `Correct. ${result.source}`
      : `Not quite. The chapter says: ${result.source}`;
    $("quizWhy").classList.remove("hidden");
    $("quizScore").textContent = `${quiz.score} / ${quiz.index + 1}`;
    if (quiz.index + 1 < quiz.questions.length) {
      $("quizNext").classList.remove("hidden");
    } else {
      finishQuiz();
    }
  } catch {
    showBanner("Could not score that answer. Is the server running?", true);
  }
}

function finishQuiz() {
  const total = quiz.questions.length;
  const line =
    quiz.score === total ? "Perfect score." : quiz.score * 2 >= total ? "Good going." : "Worth another read of the chapter.";
  $("quizScore").textContent = `${quiz.score} / ${total} · ${line}`;
  $("quizAgain").classList.remove("hidden");

  // Show what the chapter says for each answer that went wrong, then offer to
  // drill exactly those sentences with a different blank in each one.
  const misses = quiz.questions.filter((q) => quiz.results[q.id] && !quiz.results[q.id].correct);
  const box = $("quizReview");
  box.innerHTML = "";
  if (!misses.length) {
    box.classList.add("hidden");
    $("quizPractice").classList.add("hidden");
    return;
  }
  const head = document.createElement("p");
  head.className = "quiz-review-head";
  head.textContent = misses.length === 1 ? "One to review. The chapter says:" : `${misses.length} to review. The chapter says:`;
  box.appendChild(head);
  const list = document.createElement("ul");
  misses.forEach((q) => {
    const row = document.createElement("li");
    row.textContent = quiz.results[q.id].source;
    list.appendChild(row);
  });
  box.appendChild(list);
  box.classList.remove("hidden");
  $("quizPractice").textContent = misses.length === 1 ? "Practice that one" : `Practice those ${misses.length}`;
  $("quizPractice").classList.remove("hidden");
}

async function practiceMissed() {
  if (!quiz.id) return;
  try {
    const res = await fetch("/api/quiz/review", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quiz_id: quiz.id }),
    });
    if (!res.ok) {
      await handleError(res);
      return;
    }
    const data = await res.json();
    quiz.id = data.quiz_id;
    quiz.questions = data.questions || [];
    quiz.index = 0;
    quiz.answers = {};
    quiz.score = 0;
    quiz.results = {};
    $("quizReview").classList.add("hidden");
    $("quizReview").innerHTML = "";
    $("quizPractice").classList.add("hidden");
    $("quizAgain").classList.add("hidden");
    $("quizScore").textContent = "";
    showQuestion();
  } catch {
    showBanner("Could not build the review quiz. Is the server running?", true);
  }
}

async function loadSampleChapter() {
  try {
    const res = await fetch(`/api/chapter/sample?language=${encodeURIComponent(state.lang)}`, { method: "POST" });
    if (!res.ok) {
      await handleError(res);
      return;
    }
    const data = await res.json();
    state.chapterId = data.chapter.id;
    $("chapterStatus").textContent = `Teaching from “${data.chapter.title}”`;
    $("chapterStatus").classList.remove("hidden");
    await loadChapters();
    const names = { "te-IN": "Telugu", "hi-IN": "Hindi", "en-IN": "English" };
    showBanner(`Sample chapter loaded in ${names[state.lang] || "Telugu"}: ask a question, or take the quiz below.`);
    startQuiz();
  } catch {
    showBanner("Could not load the sample chapter. Is the server running?", true);
  }
}

$("quizStart").addEventListener("click", startQuiz);
$("quizClose").addEventListener("click", closeQuiz);
$("quizAgain").addEventListener("click", startQuiz);
$("quizPractice").addEventListener("click", practiceMissed);
$("quizNext").addEventListener("click", () => {
  quiz.index += 1;
  showQuestion();
});
$("sampleLoad").addEventListener("click", loadSampleChapter);

health();
loadChapters();

// ?demo=1 opens a worked example, handy for a screen recording or a judge.
if (new URLSearchParams(location.search).get("demo") === "1") {
  const samples = {
    "te-IN": "ఫోటోసింథసిస్ అంటే ఏమిటి?",
    "hi-IN": "प्रकाश संश्लेषण क्या है?",
    "en-IN": "What is photosynthesis?",
  };
  setTimeout(() => askWithText(samples[state.lang] || samples["te-IN"]), 400);
}
