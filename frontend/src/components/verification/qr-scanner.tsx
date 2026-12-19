"use client";

import { Camera, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";

type Detector = {
  detect: (source: HTMLVideoElement) => Promise<Array<{ rawValue: string }>>;
};

type DetectorConstructor = new (options: {
  formats: string[];
}) => Detector;

export function QrScanner({ onScan }: { onScan: (id: string) => void }) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const animationRef = useRef<number | null>(null);
  const [open, setOpen] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    let active = true;

    async function start() {
      const detectorConstructor = (
        window as unknown as { BarcodeDetector?: DetectorConstructor }
      ).BarcodeDetector;
      if (!detectorConstructor) {
        setError(
          "Camera QR scanning is not supported by this browser. Enter the product ID manually.",
        );
        return;
      }

      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: "environment" },
        });
        streamRef.current = stream;
        if (!videoRef.current) return;
        videoRef.current.srcObject = stream;
        await videoRef.current.play();

        const detector = new detectorConstructor({ formats: ["qr_code"] });
        const scan = async () => {
          if (!active || !videoRef.current) return;
          try {
            const codes = await detector.detect(videoRef.current);
            const value = codes[0]?.rawValue;
            if (value) {
              let id = value;
              try {
                const url = new URL(value);
                id = url.searchParams.get("product_id") || value;
              } catch {
                id = value;
              }
              onScan(id);
              setOpen(false);
              return;
            }
          } catch {
            // Continue scanning after a transient detector failure.
          }
          animationRef.current = window.requestAnimationFrame(scan);
        };
        animationRef.current = window.requestAnimationFrame(scan);
      } catch {
        setError("Camera access was denied or unavailable.");
      }
    }

    void start();
    return () => {
      active = false;
      if (animationRef.current) {
        window.cancelAnimationFrame(animationRef.current);
      }
      streamRef.current?.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    };
  }, [open, onScan]);

  return (
    <div>
      {!open ? (
        <Button type="button" variant="secondary" onClick={() => setOpen(true)}>
          <Camera size={17} />
          Scan QR with camera
        </Button>
      ) : (
        <div className="relative overflow-hidden rounded-xl border border-border bg-black">
          <video ref={videoRef} muted playsInline className="w-full" />
          <button
            type="button"
            onClick={() => setOpen(false)}
            className="absolute right-3 top-3 grid h-9 w-9 place-items-center rounded-full bg-black/70 text-white"
            aria-label="Close camera"
          >
            <X size={18} />
          </button>
        </div>
      )}
      {error && <p className="mt-2 text-xs text-red-600">{error}</p>}
    </div>
  );
}
