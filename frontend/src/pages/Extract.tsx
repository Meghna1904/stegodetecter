import React, { useState } from 'react';
import axios from 'axios';

const Extract: React.FC = () => {
    const [fileType, setFileType] = useState('image');
    const [file, setFile] = useState<File | null>(null);
    const [password, setPassword] = useState('');
    const [loading, setLoading] = useState(false);
    const [extractedMessage, setExtractedMessage] = useState<string | null>(null);
    const [isDragOver, setIsDragOver] = useState(false);
    const [copied, setCopied] = useState(false);

    const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
        if (e.target.files && e.target.files.length > 0) {
            setFile(e.target.files[0]);
            setExtractedMessage(null);
        }
    };

    const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
        e.preventDefault();
        setIsDragOver(false);
        if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
            setFile(e.dataTransfer.files[0]);
            setExtractedMessage(null);
        }
    };

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        if (!file) return;

        setLoading(true);
        setExtractedMessage(null);

        const formData = new FormData();
        formData.append('file', file);
        if (password) {
            formData.append('password', password);
        }

        try {
            const res = await axios.post(`/api/extract/${fileType}`, formData, {
                headers: { 'Accept': 'application/json' }
            });
            setExtractedMessage(res.data.message || res.data.extracted_message || 'No payload found or incorrect password.');
            setCopied(false);
        } catch (error) {
            setExtractedMessage(`Error during extraction: ${String(error)}`);
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="card">
            <div className="card-header">
                <h1>Extract Message</h1>
                <p>Recover hidden payloads from a carrier image.</p>
            </div>

            <form onSubmit={handleSubmit} id="extract-form">

                <div className="form-group">
                    <label htmlFor="fileType"><i className="fa-solid fa-file"></i> Suspect File Type</label>
                    <select
                        name="fileType"
                        id="fileType"
                        value={fileType}
                        onChange={(e) => { setFileType(e.target.value); setFile(null); setExtractedMessage(null); }}
                    >
                        <option value="image">Image</option>
                        <option value="audio">Audio (.wav)</option>
                        <option value="pdf">PDF</option>
                        <option value="docx">DOCX (Word)</option>
                    </select>
                </div>

                <div
                    className={`form-group file-drop-area ${isDragOver ? 'dragover' : ''}`}
                    onDragOver={(e) => { e.preventDefault(); setIsDragOver(true); }}
                    onDragLeave={() => setIsDragOver(false)}
                    onDrop={handleDrop}
                >
                    <i className="fa-solid fa-file-shield"></i>
                    {file ? (
                        <p className="file-msg">
                            <i className={`fa-solid ${fileType === 'image' ? 'fa-file-image' : fileType === 'audio' ? 'fa-file-audio' : fileType === 'docx' ? 'fa-file-word' : 'fa-file-pdf'}`} style={{ fontSize: '20px', color: 'var(--primary-color)' }}></i><br />
                            Selected:<br /><span>{file.name}</span>
                        </p>
                    ) : (
                        <p className="file-msg">Drag & Drop suspected {fileType} or <br /><span>Browse files</span></p>
                    )}
                    <input type="file" name="file" className="file-input" accept={fileType === 'image' ? 'image/*' : fileType === 'audio' ? '.wav' : fileType === 'docx' ? '.docx' : '.pdf'} onChange={handleFileChange} required />
                </div>

                <div className="form-group">
                    <label htmlFor="password"><i className="fa-solid fa-key"></i> Decryption Password (If applicable)</label>
                    <input
                        type="password"
                        name="password"
                        id="password"
                        placeholder="Enter password used during embedding..."
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                    />
                </div>

                <button type="submit" className="btn" disabled={loading || !file}>
                    {loading ? <><i className="fa-solid fa-circle-notch fa-spin"></i> Decoding...</> : <><i className="fa-solid fa-magnifying-glass-chart"></i> Extract Payload</>}
                </button>
            </form>

            {loading && (
                <div className="loader-wrapper">
                    <div className="spinner" style={{ borderLeftColor: '#ff3366' }}></div>
                    <div className="loader-text" style={{ color: '#ff3366' }}>Scanning LSB channels...</div>
                </div>
            )}

            {extractedMessage && (
                <div className="result-container" style={{ marginTop: '30px', animation: 'fadeUp 0.5s ease' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '15px' }}>
                        <i className="fa-solid fa-unlock-keyhole" style={{ color: 'var(--primary-color)', fontSize: '20px' }}></i>
                        <h3 style={{ margin: 0, color: 'var(--primary-color)' }}>Extraction Result</h3>
                    </div>

                    <div className="terminal-window" style={{ borderColor: 'rgba(0, 255, 156, 0.3)' }}>
                        <div className="terminal-header" style={{ background: 'rgba(0, 255, 156, 0.05)' }}>
                            <div className="terminal-dot dot-red"></div>
                            <div className="terminal-dot dot-yellow"></div>
                            <div className="terminal-dot dot-green"></div>
                            <div style={{ marginLeft: 'auto', fontFamily: '"Courier New", monospace', fontSize: '11px', color: 'rgba(255,255,255,0.5)' }}>stdout</div>
                        </div>
                        <div className="terminal-body" style={{ color: '#fff', fontSize: '15px' }}>{extractedMessage}</div>
                    </div>

                    <div style={{ display: 'flex', gap: '10px', marginTop: '14px', alignItems: 'center' }}>
                        <button
                            onClick={() => {
                                if (extractedMessage) {
                                    navigator.clipboard.writeText(extractedMessage);
                                    setCopied(true);
                                    setTimeout(() => setCopied(false), 2000);
                                }
                            }}
                            style={{
                                padding: '10px 20px',
                                borderRadius: '10px',
                                border: '1px solid rgba(0, 225, 255, 0.3)',
                                background: 'rgba(0, 225, 255, 0.08)',
                                color: 'var(--primary-color)',
                                cursor: 'pointer',
                                fontSize: '13px',
                                fontWeight: 600,
                                transition: 'all 0.2s ease',
                                fontFamily: "'Inter', sans-serif",
                            }}
                        >
                            <i className={`fa-solid ${copied ? 'fa-check' : 'fa-copy'}`} style={{ marginRight: '6px' }}></i>
                            {copied ? 'Copied!' : 'Copy to Clipboard'}
                        </button>
                        <span style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
                            {extractedMessage?.length || 0} characters
                        </span>
                    </div>
                </div>
            )}
        </div>
    );
};

export default Extract;
