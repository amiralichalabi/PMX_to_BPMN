import React, { useEffect, useRef, useState } from "react";
import BpmnViewer from "bpmn-js/lib/NavigatedViewer";

interface BpmnPreviewProps {
  xml: string;
}

export const BpmnPreview: React.FC<BpmnPreviewProps> = ({ xml }) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const viewerRef = useRef<BpmnViewer | null>(null);
  const [renderError, setRenderError] = useState<string | null>(null);

  useEffect(() => {
    if (!containerRef.current) return;
    const viewer = new BpmnViewer({ container: containerRef.current });
    viewerRef.current = viewer;

    return () => {
      viewer.destroy();
      viewerRef.current = null;
    };
  }, []);

  useEffect(() => {
    const viewer = viewerRef.current;
    if (!viewer || !xml) return;

    setRenderError(null);
    viewer
      .importXML(xml)
      .then(() => {
        const canvas = viewer.get("canvas") as { zoom: (val: string | number) => void };
        canvas.zoom("fit-viewport");
      })
      .catch((err: Error) => {
        setRenderError(err.message || "Failed to render BPMN diagram.");
      });
  }, [xml]);

  const handleZoom = (delta: number) => {
    const viewer = viewerRef.current;
    if (!viewer) return;
    const canvas = viewer.get("canvas") as { zoom: (val?: number) => number };
    const current = canvas.zoom();
    canvas.zoom(Math.max(0.2, Math.min(4, current + delta)));
  };

  const handleFit = () => {
    const viewer = viewerRef.current;
    if (!viewer) return;
    const canvas = viewer.get("canvas") as { zoom: (val: string) => void };
    canvas.zoom("fit-viewport");
  };

  return (
    <div className="preview-card">
      <div className="preview-toolbar">
        <span className="preview-title">BPMN 2.0 Diagram Preview (Read-Only)</span>
        <div className="toolbar-actions">
          <button type="button" onClick={() => handleZoom(0.2)}>Zoom In +</button>
          <button type="button" onClick={() => handleZoom(-0.2)}>Zoom Out -</button>
          <button type="button" onClick={handleFit}>Fit to Viewport</button>
        </div>
      </div>
      {renderError && <div className="alert-error">{renderError}</div>}
      <div ref={containerRef} className="bpmn-canvas" />
    </div>
  );
};
