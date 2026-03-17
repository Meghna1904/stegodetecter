import React, { useState, useEffect } from 'react';
import axios from 'axios';

const Embed: React.FC = () => {
    const [fileType, setFileType] = useState('image');
    const [file, setFile] = useState<File | null>(null);
    const [message, setMessage] = useState('');
    const [method, setMethod] = useState('sequential');
    const [password, setPassword] = useState('');
    const [passwordStrength, setPasswordStrength] = useState(0);
    const [loading, setLoading] = useState(false);
    const [isDragOver, setIsDragOver] = useState(false);
    const [successMessage, setSuccessMessage] = useState<string | null>(null);
    const [errorMessage, setErrorMessage] = useState<string | null>(null);

    const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
        if (e.target.files && e.target.files.length > 0) {
            setFile(e.target.files[0]);
        }
    };

    const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
        e.preventDefault();
        setIsDragOver(false);
        if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
            setFile(e.dataTransfer.files[0]);
        }
    };

    // Calculate password strength
    useEffect(() => {
        let strength = 0;
        if (password.length > 5) strength += 1;
        if (password.length > 8) strength += 1;
        if (/[A-Z]/.test(password)) strength += 1;
        if (/[0-9]/.test(password)) strength += 1;
        if (/[^A-Za-z0-9]/.test(password)) strength += 1;
        setPasswordStrength(strength);
    }, [password]);

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        if (!file || !message) return;

        setLoading(true);
        setSuccessMessage(null);
        setErrorMessage(null);

        const formData = new FormData();
        formData.append('file', file);
        formData.append('message', message);
        formData.append('method', method);
        formData.append('password', password);

        try {
            const res = await axios.post(`/api/embed/${fileType}`, formData, {
                responseType: 'blob'
            });

            const ext = fileType === 'audio' ? 'wav' : fileType === 'pdf' ? 'pdf' : fileType === 'docx' ? 'docx' : 'png';
            const url = window.URL.createObjectURL(new Blob([res.data]));
            const link = document.createElement('a');
            link.href = url;
            link.setAttribute('download', `stego_output.${ext}`);
            document.body.appendChild(link);
            link.click();
            link.parentNode?.removeChild(link);
            setSuccessMessage(`✅ Message embedded successfully! Your stego ${fileType} has been downloaded.`);

            // Clear form
            setFile(null);
            setMessage('');
            setPassword('');
        } catch (error: unknown) {
            const msg = (error as { response?: { data?: { error?: string } } })?.response?.data?.error || String(error);
            setErrorMessage(`❌ Embed failed: ${msg}`);
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="card">
            <div className="card-header">
                <h1>Embed Message</h1>
                <p>Hide your secret message securely within an image using advanced steganography algorithms.</p>
            </div>

            <form onSubmit={handleSubmit} id="embed-form">

                <div className="form-group">
                    <label htmlFor="fileType"><i className="fa-solid fa-file"></i> Carrier File Type</label>
                    <select
                        name="fileType"
                        id="fileType"
                        value={fileType}
                        onChange={(e) => { setFileType(e.target.value); setFile(null); }}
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
                    <i className="fa-solid fa-image"></i>
                    {file ? (
                        <p className="file-msg">
                            <i className={`fa-solid ${fileType === 'image' ? 'fa-file-image' : fileType === 'audio' ? 'fa-file-audio' : fileType === 'docx' ? 'fa-file-word' : 'fa-file-pdf'}`} style={{ fontSize: '20px', color: 'var(--primary-color)' }}></i><br />
                            Selected:<br /><span>{file.name}</span>
                        </p>
                    ) : (
                        <p className="file-msg">Drag & Drop carrier {fileType} or <br /><span>Browse files</span></p>
                    )}
                    <input type="file" name="file" className="file-input" accept={fileType === 'image' ? 'image/*' : fileType === 'audio' ? '.wav' : fileType === 'docx' ? '.docx' : '.pdf'} onChange={handleFileChange} required />
                </div>

                <div className="form-group">
                    <label htmlFor="message"><i className="fa-solid fa-comment-dots"></i> Secret Message</label>
                    <textarea
                        name="message"
                        id="message"
                        placeholder="Enter the sensitive text you wish to hide..."
                        value={message}
                        onChange={(e) => setMessage(e.target.value)}
                        required
                    />
                    <div style={{ textAlign: 'right', fontSize: '12px', color: 'var(--text-muted)', marginTop: '6px' }}>
                        {message.length} characters
                    </div>
                </div>

                {fileType === 'image' && (
                    <div className="form-group">
                        <label htmlFor="method"><i className="fa-solid fa-microchip"></i> Steganography Method</label>
                        <select
                            name="method"
                            id="method"
                            value={method}
                            onChange={(e) => setMethod(e.target.value)}
                        >
                            <option value="sequential">Sequential LSB (Fast)</option>
                            <option value="2bit">2-Bit LSB (High Capacity)</option>
                            <option value="rchannel">Red Channel Only (Stealthy)</option>
                            <option value="random">Random LSB (Cryptographic)</option>
                        </select>
                    </div>
                )}

                <div className="form-group">
                    <label htmlFor="password"><i className="fa-solid fa-key"></i> Encryption Password (Optional)</label>
                    <input type="password" name="password" id="password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Enter a secure password..." />

                    {password.length > 0 && (
                        <div style={{ marginTop: '10px', display: 'flex', gap: '5px', height: '6px' }}>
                            {[1, 2, 3, 4, 5].map((level) => (
                                <div
                                    key={level}
                                    style={{
                                        flex: 1,
                                        borderRadius: '4px',
                                        backgroundColor: passwordStrength >= level ?
                                            (passwordStrength <= 2 ? '#ff3366' : passwordStrength === 3 ? '#ffbd2e' : '#00ff9c')
                                            : 'rgba(255,255,255,0.1)',
                                        transition: 'background-color 0.3s ease'
                                    }}
                                />
                            ))}
                        </div>
                    )}
                </div>

                <button type="submit" className="btn" disabled={loading || !file || !message}>
                    {loading ? <><i className="fa-solid fa-circle-notch fa-spin"></i> Processing...</> : <><i className="fa-solid fa-lock"></i> Embed & Download Image</>}
                </button>
            </form>

            {loading && (
                <div className="loader-wrapper">
                    <div className="spinner"></div>
                    <div className="loader-text" style={{ color: '#1d5dff' }}>Encrypting and generating payload...</div>
                </div>
            )}

            {successMessage && (
                <div style={{
                    marginTop: '20px', padding: '16px 20px', borderRadius: '12px',
                    background: 'rgba(0, 225, 255, 0.1)', border: '1px solid rgba(0, 225, 255, 0.3)',
                    color: 'var(--primary-color)', fontSize: '14px', fontWeight: 600,
                    animation: 'fadeUp 0.4s ease',
                }}>
                    {successMessage}
                </div>
            )}

            {errorMessage && (
                <div style={{
                    marginTop: '20px', padding: '16px 20px', borderRadius: '12px',
                    background: 'rgba(255, 51, 102, 0.1)', border: '1px solid rgba(255, 51, 102, 0.3)',
                    color: 'var(--danger-color)', fontSize: '14px', fontWeight: 600,
                    animation: 'fadeUp 0.4s ease',
                }}>
                    {errorMessage}
                </div>
            )}
        </div>
    );
};

export default Embed;
