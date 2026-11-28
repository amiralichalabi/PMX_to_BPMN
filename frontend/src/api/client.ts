import { ConversionResponse } from "../types/conversion";

export async function convertPmxFile(file: File): Promise<ConversionResponse> {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch("/api/convert", {
    method: "POST",
    body: formData,
  });

  if (!response.ok) {
    let detail = `Conversion failed (HTTP ${response.status})`;
    try {
      const err = await response.json();
      if (err?.detail) detail = err.detail;
    } catch {
      // ignore JSON parse error
    }
    throw new Error(detail);
  }

  return (await response.json()) as ConversionResponse;
}

export function triggerBpmnDownload(xml: string, originalFilename: string): void {
  const baseName = originalFilename.replace(/\.(pmx|xml)$/i, "");
  const blob = new Blob([xml], { type: "application/xml;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${baseName}.bpmn`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
