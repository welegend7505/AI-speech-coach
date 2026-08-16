"use client";

// TEMPORARY Phase F2 test page - isolated Recorder with confirm output.
import { useState } from "react";
import Recorder from "@/components/Recorder";
import Card from "@/components/Card";
import { blobToFile } from "@/lib/audio";

export default function RecorderTest() {
  const [result, setResult] = useState(null);
  return (
    <main className="mx-auto max-w-xl px-6 py-10 space-y-6">
      <h1 className="text-2xl font-semibold">Recorder test</h1>
      <Recorder label="Test clip" onConfirm={(blob) => {
        const file = blobToFile(blob);
        setResult(`confirmed: ${file.name} (${file.type}, ${(file.size / 1024).toFixed(0)} KB)`);
      }} />
      {result && <Card className="p-4 text-sm">{result}</Card>}
    </main>
  );
}
