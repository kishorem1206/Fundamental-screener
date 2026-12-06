// Records from the microphone until you pause, then turns it into text on the backend.
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../../api";

const MOST_MS = 30000, PAUSE_MS = 5000, SPEECH_LEVEL = 0.02;

export type VoiceState = "idle" | "listening" | "working";

export function useVoiceInput(onText: (text: string) => void) {
  const [state, setState] = useState<VoiceState>("idle");
  const [error, setError] = useState("");
  const stop = useRef<(() => void) | null>(null);
  const supported = typeof MediaRecorder !== "undefined" && !!navigator.mediaDevices?.getUserMedia;

  const start = useCallback(async () => {
    setError("");
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      setError("Allow the microphone in your browser to search by voice.");
      return;
    }
    const type = ["audio/webm", "audio/mp4"].find((t) => MediaRecorder.isTypeSupported(t));
    const recorder = new MediaRecorder(stream, type ? { mimeType: type } : undefined);
    const chunks: Blob[] = [];
    const context = new AudioContext(), meter = context.createAnalyser();
    context.createMediaStreamSource(stream).connect(meter);
    const wave = new Float32Array(meter.fftSize);
    let spoke = false, lastSound = Date.now();
    const finish = () => { if (recorder.state !== "inactive") recorder.stop(); };
    const watch = setInterval(() => {
      meter.getFloatTimeDomainData(wave);
      if (Math.sqrt(wave.reduce((sum, v) => sum + v * v, 0) / wave.length) > SPEECH_LEVEL) { spoke = true; lastSound = Date.now(); }
      if (spoke && Date.now() - lastSound > PAUSE_MS) finish();
    }, 100);
    const limit = setTimeout(finish, MOST_MS);
    recorder.ondataavailable = (e) => chunks.push(e.data);
    recorder.onstop = async () => {
      clearInterval(watch);
      clearTimeout(limit);
      stream.getTracks().forEach((t) => t.stop());
      void context.close();
      stop.current = null;
      if (!spoke) {
        setState("idle");
        setError("Did not hear anything. Try again.");
        return;
      }
      setState("working");
      try {
        const { text } = await api.transcribeAudio(new Blob(chunks, { type: recorder.mimeType }));
        if (text) onText(text);
        else setError("Did not catch that. Try again.");
      } catch (e) {
        setError(e instanceof Error ? e.message : "Could not read that recording");
      }
      setState("idle");
    };
    recorder.start();
    stop.current = finish;
    setState("listening");
  }, [onText]);

  const toggle = useCallback(() => { if (stop.current) stop.current(); else void start(); }, [start]);
  useEffect(() => () => stop.current?.(), []);
  useEffect(() => {
    if (!error) return;
    const t = setTimeout(() => setError(""), 4000);
    return () => clearTimeout(t);
  }, [error]);
  return { state, error, supported, toggle };
}
