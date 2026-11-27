"use client";

import { useState } from "react";

// Set at build time (Next inlines NEXT_PUBLIC_ variables). The selfie is sent only here.
const API_URL = process.env.NEXT_PUBLIC_KESTREL_API_URL ?? "http://localhost:8000";
const MAX_SELFIES = 3; // matches the API's limit

type Match = { photo: string; score: number; url: string };
type State =
  | { kind: "idle" }
  | { kind: "searching" }
  | { kind: "done"; matches: Match[] }
  | { kind: "error"; message: string };

export default function SelfieSearch() {
  const [eventId, setEventId] = useState("");
  const [selfies, setSelfies] = useState<{ file: File; preview: string }[]>([]);
  const [state, setState] = useState<State>({ kind: "idle" });

  function choose(files: File[]) {
    // Previews are in-memory object URLs (nothing is stored); release the old ones.
    selfies.forEach((s) => URL.revokeObjectURL(s.preview));
    setSelfies(files.slice(0, MAX_SELFIES).map((file) => ({ file, preview: URL.createObjectURL(file) })));
  }

  async function search(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (selfies.length === 0) return;
    setState({ kind: "searching" });
    const form = new FormData();
    selfies.forEach((s) => form.append("selfies", s.file));
    try {
      const response = await fetch(`${API_URL}/events/${encodeURIComponent(eventId)}/search`, {
        method: "POST",
        body: form,
      });
      if (response.ok) {
        const body: { matches: Match[] } = await response.json();
        setState({ kind: "done", matches: body.matches });
      } else {
        setState({ kind: "error", message: await errorMessage(response) });
      }
    } catch {
      setState({ kind: "error", message: "We couldn't reach the search service. Check your connection and try again." });
    }
  }

  const searching = state.kind === "searching";

  return (
    <div className="flex flex-col gap-8">
      <form onSubmit={search} className="flex flex-col gap-5">
        <div className="flex flex-col gap-1.5">
          <label htmlFor="event-id" className="text-sm font-medium">
            Event code
          </label>
          <input
            id="event-id"
            name="event-id"
            required
            pattern="[A-Za-z0-9_\-]{1,64}"
            title="Letters, digits, - or _"
            autoComplete="off"
            autoCapitalize="off"
            spellCheck={false}
            value={eventId}
            onChange={(e) => setEventId(e.target.value.trim())}
            placeholder="for example sharma-wedding"
            className="rounded-lg border border-zinc-300 bg-white px-3 py-2.5 text-base outline-none focus-visible:ring-2 focus-visible:ring-zinc-900 dark:border-zinc-700 dark:bg-zinc-900 dark:focus-visible:ring-zinc-100"
          />
        </div>

        <div className="flex flex-col gap-1.5">
          <label htmlFor="selfie" className="text-sm font-medium">
            Your selfie
          </label>
          <input
            id="selfie"
            name="selfie"
            type="file"
            accept="image/*"
            capture="user"
            multiple
            required
            aria-describedby="selfie-help"
            onChange={(e) => choose(Array.from(e.target.files ?? []))}
            className="text-sm file:mr-3 file:rounded-lg file:border-0 file:bg-zinc-100 file:px-3 file:py-2 file:text-sm file:font-medium hover:file:bg-zinc-200 focus-visible:outline-2 focus-visible:outline-offset-2 dark:file:bg-zinc-800 dark:hover:file:bg-zinc-700"
          />
          <p id="selfie-help" className="text-sm text-zinc-600 dark:text-zinc-400">
            A clear photo of your face, looking at the camera. Up to {MAX_SELFIES} photos help find more of your pictures.
          </p>
          {selfies.length > 0 && (
            <div className="flex gap-2">
              {selfies.map((s, i) => (
                // eslint-disable-next-line @next/next/no-img-element -- in-memory preview; next/image can't optimise blob URLs
                <img key={s.preview} src={s.preview} alt={`Selected selfie ${i + 1}`} className="h-16 w-16 rounded-lg object-cover" />
              ))}
            </div>
          )}
        </div>

        <button
          type="submit"
          disabled={searching || selfies.length === 0 || !eventId}
          className="h-11 rounded-lg bg-zinc-900 px-5 font-medium text-white transition-colors hover:bg-zinc-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-zinc-900 disabled:cursor-not-allowed disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900 dark:hover:bg-zinc-300 dark:focus-visible:outline-zinc-100"
        >
          {searching ? "Searching…" : "Find my photos"}
        </button>
      </form>

      <section aria-live="polite" aria-busy={searching}>
        {searching && <p className="text-zinc-600 dark:text-zinc-400">Looking through the event&apos;s photos…</p>}
        {state.kind === "error" && (
          <p role="alert" className="rounded-lg bg-red-50 px-4 py-3 text-red-800 dark:bg-red-950 dark:text-red-200">
            {state.message}
          </p>
        )}
        {state.kind === "done" && state.matches.length === 0 && (
          <p className="text-zinc-600 dark:text-zinc-400">
            We didn&apos;t find you in this event&apos;s photos. Try another selfie with your face clearly visible.
          </p>
        )}
        {state.kind === "done" && state.matches.length > 0 && (
          <>
            <h2 className="mb-3 text-lg font-semibold">
              {state.matches.length} {state.matches.length === 1 ? "photo" : "photos"} of you
            </h2>
            <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3">
              {state.matches.map((match, i) => (
                <li key={match.photo}>
                  <a
                    href={match.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="block overflow-hidden rounded-lg focus-visible:outline-2 focus-visible:outline-offset-2"
                  >
                    {/* eslint-disable-next-line @next/next/no-img-element -- presigned URLs; next/image would proxy and cache guests' photos on our server */}
                    <img
                      src={match.url}
                      alt={`Event photo ${match.photo}, match ${i + 1} of ${state.matches.length}`}
                      loading="lazy"
                      className="aspect-square w-full bg-zinc-100 object-cover dark:bg-zinc-800"
                    />
                  </a>
                </li>
              ))}
            </ul>
          </>
        )}
      </section>
    </div>
  );
}

async function errorMessage(response: Response): Promise<string> {
  const detail = await response
    .json()
    .then((body: { detail?: unknown }) => (typeof body.detail === "string" ? body.detail : ""))
    .catch(() => "");
  if (response.status === 404) return "We couldn't find that event. Check the event code and try again.";
  if (response.status === 413) return "That photo is too large. Please use one under 10 MB.";
  if (response.status === 422 && detail.startsWith("no face"))
    return "We couldn't see a face in that photo. Try a well-lit selfie, looking at the camera.";
  if (response.status === 422 && detail) return `We couldn't use that photo: ${detail}.`;
  return "Something went wrong on our side. Please try again in a moment.";
}
