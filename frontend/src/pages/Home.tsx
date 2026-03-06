import React, { useState } from 'react';
import axios from 'axios';

const Home: React.FC = () => {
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
        formData.append('image', file);

        try {
            const res = await axios.post('/api/', formData, {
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
                <h1>Intent Detection</h1>
                <p>Upload an image to securely analyze it for hidden steganographic payloads or malicious intent.</p>
            </div>

            <form onSubmit={handleSubmit} id="upload-form">
                <div
                    className={`form-group file-drop-area ${isDragOver ? 'dragover' : ''}`}
                    onDragOver={(e) => { e.preventDefault(); setIsDragOver(true); }}
                    onDragLeave={() => setIsDragOver(false)}
                    onDrop={handleDrop}
                >
                    <i className="fa-solid fa-cloud-arrow-up"></i>
                    {file ? (
                        <p className="file-msg">
                            <i className="fa-solid fa-file-image" style={{ fontSize: '20px', color: 'var(--primary-color)' }}></i><br />
                            Selected:<br /><span>{file.name}</span>
                        </p>
                    ) : (
                        <p className="file-msg">Drag & Drop an image here or <br /><span>Browse files</span></p>
                    )}
                    <input type="file" name="image" className="file-input" accept="image/*" onChange={handleFileChange} required />
                </div>

                <button type="submit" className="btn" disabled={loading || !file}>
                    {loading ? <><i className="fa-solid fa-circle-notch fa-spin"></i> Processing...</> : <><i className="fa-solid fa-microscope"></i> Analyze Image</>}
                </button>
            </form>

            {loading && (
                <div className="loader-wrapper">
                    <div className="spinner"></div>
                    <div className="loader-text">Analyzing image signatures...</div>
                </div>
            )}

            {result && (
                <div className="result-container" style={{ animation: 'fadeUp 0.5s ease' }}>
                    <div className={`result-badge ${result.verdict === 'STEGO' ? 'stego' : 'clean'}`}>
                        {result.verdict === 'STEGO' ? (
                            <i className="fa-solid fa-triangle-exclamation"></i>
                        ) : result.verdict === 'ERROR' ? (
                            <i className="fa-solid fa-circle-xmark"></i>
                        ) : (
                            <i className="fa-solid fa-check-circle"></i>
                        )}
                        <span>{result.verdict} DETECTED</span>
                    </div>

                    <div className="terminal-window">
                        <div className="terminal-header">
                            <div className="terminal-dot dot-red"></div>
                            <div className="terminal-dot dot-yellow"></div>
                            <div className="terminal-dot dot-green"></div>
                        </div>
                        <div className="terminal-body">
                            {result.details && Array.isArray(result.details) ? result.details.map((line, idx) => (
                                <div key={idx}>{line}</div>
                            )) : result.details}
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
};

export default Home;
