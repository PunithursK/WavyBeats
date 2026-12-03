import { useCallback, useEffect, useRef, useState } from "react";
import { connectRealtime, request, uploadSongs } from "../services/api.js";

const frameListeners = new Set();
const pendingFrameUrls = new Map();
let latestFrameUrl = "";
let latestFrameAt = 0;
const FAVORITES_STORAGE_KEY = "wavybeats-favorites";
const LEGACY_FAVORITES_STORAGE_KEY = "gesture-music-favorites";

function loadFavorites() {
  try {
    const saved = JSON.parse(
      window.localStorage.getItem(FAVORITES_STORAGE_KEY)
      || window.localStorage.getItem(LEGACY_FAVORITES_STORAGE_KEY)
      || "[]",
    );
    return Array.isArray(saved)
      ? [...new Set(saved.filter((name) => typeof name === "string"))]
      : [];
  } catch (storageError) {
    console.error("Could not load saved favorites.", storageError);
    return [];
  }
}

export function subscribeToFrames(listener) {
  frameListeners.add(listener);
  return () => frameListeners.delete(listener);
}

export function getLatestFrameUrl() {
  return latestFrameUrl;
}

export function getLatestFrameAt() {
  return latestFrameAt;
}

function publishFrame(blob) {
  const nextUrl = URL.createObjectURL(new Blob([blob], { type: "image/jpeg" }));
  const previousUrl = latestFrameUrl;
  latestFrameUrl = nextUrl;
  latestFrameAt = Date.now();
  frameListeners.forEach((listener) => listener());
  if (previousUrl) {
    const timer = window.setTimeout(() => {
      URL.revokeObjectURL(previousUrl);
      pendingFrameUrls.delete(previousUrl);
    }, 1000);
    pendingFrameUrls.set(previousUrl, timer);
  }
}

function clearFrame() {
  const previousUrl = latestFrameUrl;
  latestFrameUrl = "";
  latestFrameAt = 0;
  frameListeners.forEach((listener) => listener());
  if (previousUrl) URL.revokeObjectURL(previousUrl);
  pendingFrameUrls.forEach((timer, url) => {
    window.clearTimeout(timer);
    URL.revokeObjectURL(url);
  });
  pendingFrameUrls.clear();
}

export function usePlayer() {
  const [status, setStatus] = useState(null);
  const [songs, setSongs] = useState([]);
  const [cameras, setCameras] = useState([]);
  const [camerasLoading, setCamerasLoading] = useState(false);
  const [connection, setConnection] = useState("connecting");
  const [error, setError] = useState("");
  const [favoriteNames, setFavoriteNames] = useState(loadFavorites);
  const retryDelay = useRef(500);

  useEffect(() => {
    try {
      window.localStorage.setItem(FAVORITES_STORAGE_KEY, JSON.stringify(favoriteNames));
    } catch (storageError) {
      setError(`Favorites could not be saved in this browser: ${storageError.message}`);
    }
  }, [favoriteNames]);

  const refreshSongs = useCallback(async () => {
    const result = await request("/api/songs");
    setSongs(result.songs);
  }, []);

  const refreshCameras = useCallback(async () => {
    setCamerasLoading(true);
    try {
      const result = await request("/api/cameras");
      setCameras(result.cameras);
    } finally {
      setCamerasLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    let socket;
    let retryTimer;

    const openSocket = () => {
      if (!active) return;
      setConnection("connecting");
      socket = connectRealtime();
      socket.binaryType = "blob";
      socket.onopen = () => {
        retryDelay.current = 500;
        setConnection("online");
        request("/api/status").then(setStatus).catch((requestError) => setError(requestError.message));
        refreshSongs().catch((requestError) => setError(requestError.message));
      };
      socket.onmessage = (event) => {
        if (typeof event.data === "string") {
          try {
            const nextStatus = JSON.parse(event.data);
            if (!nextStatus.backend || !nextStatus.camera) return;
            setStatus(nextStatus);
            if (!nextStatus.camera.connected || !nextStatus.camera.preview_enabled) {
              clearFrame();
            }
          } catch (statusError) {
            console.error("Could not read backend status message.", statusError);
          }
          return;
        }
        if (event.data instanceof Blob || event.data instanceof ArrayBuffer) {
          publishFrame(event.data);
        }
      };
      socket.onerror = () => socket.close();
      socket.onclose = () => {
        if (!active) return;
        setConnection("offline");
        setStatus(null);
        clearFrame();
        retryTimer = window.setTimeout(openSocket, retryDelay.current);
        retryDelay.current = Math.min(retryDelay.current * 1.7, 8000);
      };
    };

    openSocket();
    return () => {
      active = false;
      window.clearTimeout(retryTimer);
      if (socket) socket.close();
      clearFrame();
    };
  }, [refreshSongs]);

  const act = useCallback(async (path, body) => {
    setError("");
    try {
      const nextStatus = await request(path, {
        method: "POST",
        body: JSON.stringify(body ?? {}),
      });
      setStatus(nextStatus);
      if (path === "/api/next" || path === "/api/previous" || path === "/api/play") {
        refreshSongs().catch((requestError) => setError(requestError.message));
      }
      return nextStatus;
    } catch (actionError) {
      setError(actionError.message);
      throw actionError;
    }
  }, [refreshSongs]);

  const upload = useCallback(async (files, onProgress) => {
    setError("");
    try {
      const result = await uploadSongs(files, onProgress);
      if (result.uploaded.length) await refreshSongs();
      return result;
    } catch (uploadError) {
      setError(uploadError.message);
      throw uploadError;
    }
  }, [refreshSongs]);

  const removeSong = useCallback(async (songName) => {
    setError("");
    try {
      const result = await request("/api/songs", {
        method: "DELETE",
        body: JSON.stringify({ song: songName }),
      });
      setSongs(result.songs);
      setStatus(result.status);
      setFavoriteNames((current) => current.filter((name) => name !== songName));
      return result;
    } catch (removeError) {
      setError(removeError.message);
      throw removeError;
    }
  }, []);

  const toggleFavorite = useCallback((songName) => {
    setFavoriteNames((current) => current.includes(songName)
      ? current.filter((name) => name !== songName)
      : [...current, songName]);
  }, []);

  return {
    status,
    songs,
    cameras,
    camerasLoading,
    connection,
    error,
    setError,
    act,
    upload,
    removeSong,
    favoriteNames,
    toggleFavorite,
    refreshSongs,
    refreshCameras,
  };
}
