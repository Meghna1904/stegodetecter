import React, { useState } from 'react';
import axios from 'axios';

const Embed: React.FC = () => {
    const [file, setFile] = useState<File | null>(null);
    const [message, setMessage] = useState('');
    const [method, setMethod] = useState('sequential');
    const [password, setPassword] = useState('');
    const [loading, setLoading] = useState(false);
    const [isDragOver, setIsDragOver] = useState(false);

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

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        if (!file || !message) return;

        setLoading(true);

        const formData = new FormData();
        formData.append('image', file);
        formData.append('message', message);
        formData.append('method', method);
        formData.append('password', password);

        try {
            const res = await axios.post('/api/embed', formData, {
                responseType: 'blob'
            });

            // Create download link for the embedded image blob
            const url = window.URL.createObjectURL(new Blob([res.data]));
            const link = document.createElement('a');
            link.href = url;
            link.setAttribute('download', 'stego_output.png');
            document.body.appendChild(link);
            link.click();
            link.parentNode?.removeChild(link);

            // Clear form
            setFile(null);
            setMessage('');
            setPassword('');
        } catch (error) {
            console.error('Embed failed:', error);
            alert('Failed to embed message. See console for details.');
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

                <div
                    className={`form-group file-drop-area ${isDragOver ? 'dragover' : ''}`}
                    onDragOver={(e) => { e.preventDefault(); setIsDragOver(true); }}
                    onDragLeave={() => setIsDragOver(false)}
                    onDrop={handleDrop}
                >
                    <i className="fa-solid fa-image"></i>
                    {file ? (
                        <p className="file-msg">
                            <i className="fa-solid fa-file-image" style={{ fontSize: '20px', color: 'var(--primary-color)' }}></i><br />
                            Selected:<br /><span>{file.name}</span>
                        </p>
                    ) : (
                        <p className="file-msg">Drag & Drop carrier image or <br /><span>Browse files</span></p>
                    )}
                    <input type="file" name="image" className="file-input" accept="image/*" onChange={handleFileChange} required />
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
                </div>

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

                <div className="form-group">
                    <label htmlFor="password"><i className="fa-solid fa-key"></i> Encryption Password (Optional)</label>
                    <input
                        type="password"
                        name="password"
                        id="password"
                        placeholder="Add an extra layer of security"
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                    />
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
        </div>
    );
};

export default Embed;
