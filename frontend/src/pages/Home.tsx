import React, { useState } from 'react';
import axios from 'axios';

const Home: React.FC = () => {
    const [fileType, setFileType] = useState('image');
    const [file, setFile] = useState<File | null>(null);
    const [loading, setLoading] = useState(false);
    const [result, setResult] = useState<{ verdict: string, details: string[] } | null>(null);
    const [isDragOver, setIsDragOver] = useState(false);

    const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
        if (e.target.files && e.target.files.length > 0) {
            setFile(e.target.files[0]);
            setResult(null); // Clear old results
        }
    };

    const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
        e.preventDefault();
        setIsDragOver(false);
        if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
            setFile(e.dataTransfer.files[0]);
            setResult(null);
        }
    };

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        if (!file) return;

        setLoading(true);
        setResult(null);

        const formData = new FormData();
        formData.append('file', file);

        try {
            const res = await axios.post(`/api/predict/${fileType}`, formData, {
                headers: { 'Accept': 'application/json' }
            });
            setResult(res.data);
        } catch (error) {
            setResult({ verdict: "ERROR", details: ["An error occurred while communicating with the server.", String(error)] });
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="card">
            <div className="card-header">
                <h1>Advanced Threat Intelligence</h1>
                <p>Upload a file to securely analyze it for hidden steganographic payloads or malicious intent using advanced Deep Learning.</p>
            </div>

            <form onSubmit={handleSubmit} id="upload-form">
                <div className="form-group">
                    <label htmlFor="fileType"><i className="fa-solid fa-file"></i> Target File Type</label>
                    <select
                        name="fileType"
                        id="fileType"
                        value={fileType}
                        onChange={(e) => { setFileType(e.target.value); setFile(null); setResult(null); }}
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
                    <i className="fa-solid fa-cloud-arrow-up"></i>
                    {file ? (
                        <p className="file-msg">
                            <i className={`fa-solid ${fileType === 'image' ? 'fa-file-image' : fileType === 'audio' ? 'fa-file-audio' : fileType === 'docx' ? 'fa-file-word' : 'fa-file-pdf'}`} style={{ fontSize: '20px', color: 'var(--primary-color)' }}></i><br />
                            Selected:<br /><span>{file.name}</span>
                        </p>
                    ) : (
                        <p className="file-msg">Drag & Drop a {fileType} here or <br /><span>Browse files</span></p>
                    )}
                    <input type="file" name="file" className="file-input" accept={fileType === 'image' ? 'image/*' : fileType === 'audio' ? '.wav' : fileType === 'docx' ? '.docx' : '.pdf'} onChange={handleFileChange} required />
                </div>

                <button type="submit" className="btn" disabled={loading || !file}>
                    {loading ? <><i className="fa-solid fa-circle-notch fa-spin"></i> Analyzing {fileType === 'image' ? 'Image Signatures' : fileType === 'audio' ? 'Audio Patterns' : fileType === 'docx' ? 'Document Structure' : 'PDF Structure'}...</> : <><i className="fa-solid fa-microscope"></i> Initiate Deep Scan</>}
                </button>
            </form>

            {loading && (
                <div className="loader-wrapper">
                    <div className="spinner"></div>
                    <div className="loader-text">
                        {fileType === 'image' ? 'Extracting structural entropy...' : fileType === 'audio' ? 'Analyzing spectral frequencies...' : fileType === 'docx' ? 'Scanning DOCX XML layers & macros...' : 'Scanning PDF structure & EOF markers...'}
                    </div>
                </div>
            )}

            {result && (
                <div className="result-container" style={{ animation: 'fadeUp 0.5s ease' }}>
                    <div className={`result-badge ${result.verdict.toUpperCase() === 'STEGO' || result.verdict.toUpperCase() === 'MALICIOUS'
                        ? 'stego'
                        : result.verdict.toUpperCase() === 'SUSPICIOUS'
                            ? 'suspicious'
                            : 'clean'
                        }`}>
                        {result.verdict.toUpperCase() === 'STEGO' || result.verdict.toUpperCase() === 'MALICIOUS' ? (
                            <><i className="fa-solid fa-triangle-exclamation"></i> MALICIOUS PAYLOAD DETECTED</>
                        ) : result.verdict.toUpperCase() === 'SUSPICIOUS' ? (
                            <><i className="fa-solid fa-circle-exclamation"></i> SUSPICIOUS — HIDDEN CONTENT DETECTED</>
                        ) : (
                            <><i className="fa-solid fa-check-circle"></i> FILE IS SECURE</>
                        )}
                    </div>

                    <div style={{ marginTop: '10px', marginBottom: '25px' }}>
                        <span style={{
                            padding: '6px 14px',
                            borderRadius: '20px',
                            backgroundColor:
                                result.verdict.toUpperCase() === 'STEGO' || result.verdict.toUpperCase() === 'MALICIOUS'
                                    ? 'rgba(255, 51, 102, 0.2)'
                                    : result.verdict.toUpperCase() === 'SUSPICIOUS'
                                        ? 'rgba(255, 189, 46, 0.2)'
                                        : 'rgba(0, 255, 156, 0.2)',
                            color:
                                result.verdict.toUpperCase() === 'STEGO' || result.verdict.toUpperCase() === 'MALICIOUS'
                                    ? 'var(--danger-color)'
                                    : result.verdict.toUpperCase() === 'SUSPICIOUS'
                                        ? '#ffbd2e'
                                        : 'var(--primary-color)',
                            fontSize: '13px',
                            fontWeight: 'bold',
                        }}>
                            THREAT LEVEL: {
                                result.verdict.toUpperCase() === 'STEGO' || result.verdict.toUpperCase() === 'MALICIOUS'
                                    ? 'CRITICAL'
                                    : result.verdict.toUpperCase() === 'SUSPICIOUS'
                                        ? 'ELEVATED'
                                        : 'MINIMAL'
                            }
                        </span>
                    </div>

                    <div className="terminal-window">
                        <div className="terminal-header">
                            <div className="terminal-dot dot-red"></div>
                            <div className="terminal-dot dot-yellow"></div>
                            <div className="terminal-dot dot-green"></div>
                        </div>
                        <div className="terminal-body" style={{ fontSize: '13px', lineHeight: 1.8 }}>
                            {result.details && Array.isArray(result.details) ? result.details.map((line: string, idx: number) => (
                                <div key={idx} style={{
                                    minHeight: line === '' ? '10px' : 'auto',
                                    fontWeight: line.startsWith('━') || line.startsWith('🚨') || line.startsWith('⚠️') || line.startsWith('✅') ? 700 : 400,
                                    color: line.startsWith('🚨') ? '#ff3366'
                                        : line.startsWith('⚠️') ? '#ffbd2e'
                                            : line.startsWith('✅') ? '#00e1ff'
                                                : line.startsWith('🔴') ? '#ff6b6b'
                                                    : line.startsWith('🟢') ? '#4ecdc4'
                                                        : 'inherit',
                                }}>{line}</div>
                            )) : <div>{result.details}</div>}
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
};

export default Home;
