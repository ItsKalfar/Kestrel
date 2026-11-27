import SelfieSearch from "./selfie-search";

export default function Home() {
  return (
    <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col gap-8 px-4 py-10 sm:py-16">
      <header className="flex flex-col gap-2">
        <h1 className="text-3xl font-semibold tracking-tight">Find your photos</h1>
        <p className="text-zinc-600 dark:text-zinc-400">
          Enter the event code and take a selfie. We&apos;ll show every photo you appear in. Your selfie is used only
          for this search and is never stored.
        </p>
      </header>
      <SelfieSearch />
    </main>
  );
}
