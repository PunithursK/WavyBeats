const API_URL = "http://127.0.0.1:8000";

export async function request(path, options = {}) {
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(body.detail || `Backend request failed (${response.status}).`);
  }
  return body;
}

export function uploadSongs(files, onProgress) {
  return new Promise((resolve, reject) => {
    const formData = new FormData();
    files.forEach((file) => formData.append("files", file, file.name));
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_URL}/api/songs/upload`);
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(Math.round((event.loaded / event.total) * 100));
    };
    xhr.onload = () => {
      let body = {};
      try {
        body = JSON.parse(xhr.responseText);
      } catch {
        reject(new Error(`Backend returned an invalid response (${xhr.status}).`));
        return;
      }
      if (xhr.status < 200 || xhr.status >= 300) {
        reject(new Error(body.detail || `Song upload failed (${xhr.status}).`));
        return;
      }
      resolve(body);
    };
    xhr.onerror = () => reject(new Error("Could not reach the backend to upload songs."));
    xhr.onabort = () => reject(new Error("Song upload was cancelled."));
    xhr.send(formData);
  });
}

export function connectRealtime() {
  return new WebSocket("ws://127.0.0.1:8000/api/ws");
}
