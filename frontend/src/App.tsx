import React, { useState } from "react";
import { convertPmxFile, triggerBpmnDownload } from "./api/client";
import { BpmnPreview } from "./components/BpmnPreview";
import { ConversionResponse } from "./types/conversion";

export default function App() {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ConversionResponse | null>(null);

  const handleFileSelect = (file: File | null) => {
    setSelectedFile(file);
    setError(null);
    setResult(null);
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      handleFileSelect(e.dataTransfer.files[0]);
    }
  };

  const handleConvert = async () => {
    if (!selectedFile) return;
    setLoading(true);
    setError(null);
    try {
      const res = await convertPmxFile(selectedFile);
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unexpected conversion error.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="app-shell">
      <header className="app-header">
        <div>
          <h1>PMX to BPMN 2.0 Converter</h1>
          <p>Semantic migration tool for ProcessMaker (.pmx / .xml) exports</p>
        </div>
        {result && (
          <button
            className="btn-primary"
            onClick={() => triggerBpmnDownload(result.bpmn_xml, result.report.original_filename)}
          >
            Download .bpmn
          </button>
        )}
      </header>

      <main className="app-main">
        <section className="upload-panel">
          <div
            className={`dropzone ${isDragging ? "dragging" : ""}`}
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={handleDrop}
          >
            <input
              id="pmx-input"
              type="file"
              accept=".pmx,.xml"
              onChange={(e) => handleFileSelect(e.target.files?.[0] ?? null)}
            />
            <label htmlFor="pmx-input">
              <strong>Drag &amp; drop a ProcessMaker .pmx / .xml file here</strong>
              <span>or click to browse (max 20 MB)</span>
            </label>
          </div>

          {selectedFile && (
            <div className="file-bar">
              <div>
                <strong>{selectedFile.name}</strong> ({(selectedFile.size / 1024).toFixed(1)} KB)
              </div>
              <button className="btn-primary" onClick={handleConvert} disabled={loading}>
                {loading ? "Converting..." : "Convert to BPMN"}
              </button>
            </div>
          )}

          {error && <div className="alert-error">{error}</div>}
        </section>

        {result && (
          <>
            <section className="stats-grid">
              <div className="stat-card">
                <span>Process Name</span>
                <strong>{result.report.process_name}</strong>
              </div>
              <div className="stat-card">
                <span>ProcessMaker Version</span>
                <strong>{result.report.detected_pm_version}</strong>
              </div>
              <div className="stat-card">
                <span>Mapped / Detected</span>
                <strong>
                  {result.report.mapped_elements} / {result.report.detected_elements}
                </strong>
              </div>
              <div className="stat-card">
                <span>Warnings / Errors</span>
                <strong>
                  {result.report.warning_count} / {result.report.error_count}
                </strong>
              </div>
            </section>

            <BpmnPreview xml={result.bpmn_xml} />

            <section className="issues-grid">
              <div className="panel-box">
                <h3>Warnings &amp; Validation Errors</h3>
                {result.report.errors.length === 0 && result.report.warnings.length === 0 ? (
                  <p className="muted">No warnings or validation errors.</p>
                ) : (
                  <ul className="issue-list">
                    {result.report.errors.map((e, i) => (
                      <li key={`err-${i}`} className="issue-error">
                        <strong>[{e.code}]</strong> {e.message}
                      </li>
                    ))}
                    {result.report.warnings.map((w, i) => (
                      <li key={`warn-${i}`} className="issue-warning">
                        <strong>[{w.code}]</strong> {w.message}
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="panel-box">
                <h3>Non-Migratable ProcessMaker Artifacts</h3>
                <p className="muted">
                  DynaForms, PHP Triggers, and assignments are reported separately and require manual migration.
                </p>
                {Object.keys(result.report.non_migratable_artifacts).length === 0 ? (
                  <p className="muted">None detected.</p>
                ) : (
                  Object.entries(result.report.non_migratable_artifacts).map(([cat, items]) => (
                    <div key={cat} className="artifact-group">
                      <h4>{cat.toUpperCase()} ({items.length})</h4>
                      <ul>
                        {items.map((item, idx) => (
                          <li key={`${cat}-${idx}`}>
                            <strong>{item.name}</strong> — {item.details}
                          </li>
                        ))}
                      </ul>
                    </div>
                  ))
                )}
              </div>
            </section>
          </>
        )}
      </main>
    </div>
  );
}
