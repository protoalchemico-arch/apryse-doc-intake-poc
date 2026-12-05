import { useEffect, useRef, useState } from 'react';
import WebViewer from '@pdftron/webviewer';

const PRESETS = [
  { label: 'Emails', rx: '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}' },
  { label: 'IBAN', rx: '[A-Z]{2}[0-9]{2}(?:\\s?[0-9A-Z]){11,30}' },
  { label: 'DNI/NIE', rx: '\\b(?:[0-9]{8}|[XYZ][0-9]{7})[- ]?[A-Z]\\b' },
  {
    label: 'All PII',
    rx: '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}|[A-Z]{2}[0-9]{2}(?:\\s?[0-9A-Z]){11,30}|\\b(?:[0-9]{8}|[XYZ][0-9]{7})[- ]?[A-Z]\\b',
  },
];

export default function App() {
  const viewerDiv = useRef(null);
  const instanceRef = useRef(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [pattern, setPattern] = useState(PRESETS[0].rx);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const boxesRef = useRef([]);

  useEffect(() => {
    if (instanceRef.current) return;
    WebViewer(
      {
        path: '/lib/webviewer',
        enableRedaction: true,
        initialDoc: 'https://pdftron.s3.amazonaws.com/downloads/pl/demo-annotated.pdf',
        licenseKey: import.meta.env.VITE_APRYSE_CLIENT_KEY || '',
      },
      viewerDiv.current
    ).then((instance) => {
      instanceRef.current = instance;
      instance.UI.enableElements(['toolbarGroup-Redact']);
      instance.UI.setToolbarGroup('toolbarGroup-Redact');

      instance.Core.annotationManager.addEventListener('annotationChanged', () => {
        const list = [
          ...(instance.Core.annotationManager.getRedactionList
            ? instance.Core.annotationManager.getRedactionList()
            : []),
          ...instance.Core.annotationManager.getAnnotationsList(),
        ];
        const unique = Array.from(new Set(list)).filter(
          (a) =>
            (a.ToolName || '').includes('Redaction') ||
            (a.Subject || '').toLowerCase().includes('redact') ||
            a.constructor?.name?.includes('Redaction')
        );
        boxesRef.current = unique.map((a) => ({
          page: Number(a.PageNumber || 1),
          x: Number(a.X ?? a.getRect?.().x1 ?? 0),
          y: Number(a.Y ?? a.getRect?.().y1 ?? 0),
          width: Number(a.Width ?? ((a.getRect?.().x2 ?? 0) - (a.getRect?.().x1 ?? 0))),
          height: Number(a.Height ?? ((a.getRect?.().y2 ?? 0) - (a.getRect?.().y1 ?? 0))),
        }));
      });
    });
  }, []);

  const handleFileChange = (e) => {
    const file = e.target.files?.[0];
    if (!file || !instanceRef.current) return;
    setSelectedFile(file);
    setResult(null);
    boxesRef.current = [];
    instanceRef.current.UI.loadDocument(file, { filename: file.name });
  };

  const handleProcess = async () => {
    if (!instanceRef.current) return;
    setLoading(true);
    try {
      const { documentViewer } = instanceRef.current.Core;
      const doc = documentViewer.getDocument();
      setResult(null);

      const filename = selectedFile?.name || 'demo-annotated.pdf';
      const baseName = filename.replace(/\.[^.]+$/, '');
      const outFilename = `redacted_${baseName}.pdf`;

      const formData = new FormData();
      if (selectedFile) {
        // Send original PDF or Office file directly so backend converts & scrubs in memory
        formData.append('file', selectedFile, filename);
      } else {
        const data = await doc.getFileData({ xfdfString: '' });
        const blob = new Blob([data], { type: 'application/pdf' });
        formData.append('file', blob, filename);
      }

      formData.append('redact_pattern', pattern);
      formData.append('manual_redactions', JSON.stringify(boxesRef.current));

      const response = await fetch('http://localhost:8000/process-document', {
        method: 'POST',
        body: formData,
      });
      if (!response.ok) {
        const errText = await response.text();
        throw new Error(errText || `HTTP ${response.status}`);
      }
      const json = await response.json();
      setResult({ ...json, outFilename });

      const binary = atob(json.processed_pdf_base64);
      const bytes = new Uint8Array(binary.length);
      for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
      const processedBlob = new Blob([bytes], { type: 'application/pdf' });

      boxesRef.current = [];
      instanceRef.current.UI.loadDocument(processedBlob, { filename: outFilename });
    } catch (err) {
      alert(`Processing failed: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ display: 'flex', height: '100vh', width: '100vw', fontFamily: 'system-ui, sans-serif' }}>
      <aside style={{ width: '350px', padding: '20px', background: '#1e293b', color: '#f8fafc', overflowY: 'auto' }}>
        <h2 style={{ marginTop: 0, fontSize: '18px' }}>Apryse Intake & Compliance PoC</h2>
        <p style={{ fontSize: '12px', color: '#94a3b8' }}>
          Client-side WebViewer + Python Server SDK (<code>PDFNet</code>) permanent redaction & extraction.
        </p>

        <div style={{ marginTop: '16px' }}>
          <label style={{ display: 'block', fontSize: '13px', fontWeight: 'bold', marginBottom: '6px' }}>
            1. Upload PDF or Office Doc (or use default demo):
          </label>
          <input
            type="file"
            accept=".pdf,.docx,.xlsx,.pptx,.doc"
            onChange={handleFileChange}
            style={{ width: '100%', fontSize: '12px' }}
          />
        </div>

        <div style={{ marginTop: '16px' }}>
          <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap', marginBottom: '8px' }}>
            {PRESETS.map((item) => (
              <button
                key={item.label}
                type="button"
                onClick={() => setPattern(item.rx)}
                style={{
                  padding: '4px 8px',
                  fontSize: '12px',
                  background: '#334155',
                  color: '#f8fafc',
                  border: '1px solid #475569',
                  borderRadius: '4px',
                  cursor: 'pointer',
                }}
              >
                {item.label}
              </button>
            ))}
          </div>

          <label style={{ display: 'block', fontSize: '13px', fontWeight: 'bold', marginBottom: '6px' }}>
            2. Server Regex Redaction Pattern:
          </label>
          <input
            type="text"
            value={pattern}
            onChange={(e) => setPattern(e.target.value)}
            style={{
              width: '100%',
              padding: '8px',
              borderRadius: '4px',
              border: '1px solid #475569',
              background: '#0f172a',
              color: '#f8fafc',
              fontSize: '12px',
              boxSizing: 'border-box',
            }}
          />
        </div>

        <button
          onClick={handleProcess}
          disabled={loading}
          style={{
            marginTop: '14px',
            width: '100%',
            padding: '10px',
            background: '#2563eb',
            color: '#fff',
            border: 'none',
            borderRadius: '6px',
            fontWeight: 'bold',
            cursor: 'pointer',
            fontSize: '13px',
          }}
        >
          {loading ? 'Processing on Server...' : '3. Run Server Redaction & Extract'}
        </button>

        {result && (
          <a
            href={`data:application/pdf;base64,${result.processed_pdf_base64}`}
            download={result.outFilename}
            style={{
              display: 'block',
              textAlign: 'center',
              marginTop: '10px',
              padding: '9px 12px',
              background: '#16a34a',
              color: '#fff',
              textDecoration: 'none',
              borderRadius: '6px',
              fontWeight: 'bold',
              fontSize: '13px',
            }}
          >
            Download Redacted PDF
          </a>
        )}

        {result && (
          <div style={{ marginTop: '14px', padding: '12px', background: '#f8fafc', color: '#0f172a', borderRadius: '6px', fontSize: '12px' }}>
            <div><strong>Source Format:</strong> {result.source_format?.toUpperCase()}</div>
            <div style={{ marginTop: '4px' }}><strong>Pages:</strong> {result.page_count}</div>
            <div style={{ marginTop: '4px' }}><strong>Permanent Redactions Applied:</strong> {result.redaction_count}</div>
            <div style={{ marginTop: '4px' }}><strong>Metadata Scrubbed:</strong> {result.metadata_scrubbed ? 'Yes' : 'No'}</div>
            <div style={{ marginTop: '8px', fontWeight: 'bold' }}>Extracted Text Preview:</div>
            <pre style={{ whiteSpace: 'pre-wrap', maxHeight: '220px', overflowY: 'auto', background: '#e2e8f0', padding: '8px', borderRadius: '4px', marginTop: '4px', fontSize: '11px' }}>
              {result.extracted_text_preview}
            </pre>
          </div>
        )}
      </aside>

      <main style={{ flex: 1, height: '100%' }} ref={viewerDiv} />
    </div>
  );
}
