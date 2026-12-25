// The only place that talks to the server. Every failure becomes a Problem with a code
// that text.js has a sentence for.

const MAX_FILE_BYTES = 10 * 1024 * 1024;
const FILE_TYPES = ["image/jpeg", "image/png", "image/webp"];

export class Problem extends Error {
  constructor(code) {
    super(code);
    this.code = code;
  }
}

async function request(url, options) {
  let response;
  try {
    response = await fetch(url, options);
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new Problem("offline");
  }
  const answer = await response.json().catch(() => ({}));
  if (!response.ok) throw new Problem(answer.error ?? "unexpected");
  return answer;
}

export const fetchSamples = () => request("api/samples");
export const fetchResults = () => request("api/results");
export const sampleUrl = (id) => `api/samples/${encodeURIComponent(id)}.jpg`;

/** `photo` is {id} for a sample or {file} for an upload. */
export function analyze(photo, cellRadius, signal) {
  const form = new FormData();
  if (photo.file) form.append("file", photo.file);
  else form.append("sample", photo.id);
  if (cellRadius) form.append("cell_radius", cellRadius);
  return request("api/analyze", { method: "POST", body: form, signal });
}

/** Say no before sending ten megabytes. The server checks again. */
export function checkFile(file) {
  if (!FILE_TYPES.includes(file.type)) throw new Problem("not_an_image");
  if (file.size > MAX_FILE_BYTES) throw new Problem("too_large");
}
