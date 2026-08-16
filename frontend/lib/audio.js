// Small audio helpers shared by the recording pages.

// MediaRecorder blob -> File with the right extension for the backend's
// allow-list (.webm from Chrome/Firefox, .mp4 from Safari).
export function blobToFile(blob, base = "recording") {
  const ext = blob.type.includes("mp4") ? "mp4" : "webm";
  const type = ext === "mp4" ? "audio/mp4" : "audio/webm";
  return new File([blob], `${base}.${ext}`, { type });
}

export function formatSeconds(total) {
  const m = Math.floor(total / 60);
  const s = total % 60;
  return `${m}:${String(s).padStart(2, "0")}`;
}
