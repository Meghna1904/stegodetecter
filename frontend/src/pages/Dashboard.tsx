import React, { useEffect, useState } from 'react';
import { NavLink } from 'react-router-dom';

const Dashboard: React.FC = () => {
    const [analyzeCount, setAnalyzeCount] = useState(0);
    const [embedCount, setEmbedCount] = useState(0);
    const [supportedCount, setSupportedCount] = useState(0);
    const [modelCount, setModelCount] = useState(0);

    useEffect(() => {
        const animate = (setter: React.Dispatch<React.SetStateAction<number>>, target: number, duration: number) => {
            let start = 0;
            const step = Math.ceil(target / (duration / 16));
            const timer = setInterval(() => {
                start = Math.min(start + step, target);
                setter(start);
                if (start >= target) clearInterval(timer);
            }, 16);
        };
        animate(setAnalyzeCount, 3, 800);
        animate(setEmbedCount, 5, 1000);
        animate(setSupportedCount, 4, 700);
        animate(setModelCount, 6, 1200);
    }, []);

    const features = [
        {
            icon: 'fa-microscope',
            title: 'Threat Analysis',
            desc: 'Multi-model detection combining Static CNN analysis with Dynamic behavioral simulation for images, audio, PDFs & DOCX.',
            link: '/',
            linkText: 'Analyze File',
            color: 'var(--primary-color)',
        },
        {
            icon: 'fa-lock',
            title: 'Secure Embedding',
            desc: 'Hide confidential messages inside images (4 methods), audio (.wav LSB), PDF metadata, or DOCX comments — all password-protected.',
            link: '/embed',
            linkText: 'Embed Message',
            color: '#1d5dff',
        },
        {
            icon: 'fa-magnifying-glass-chart',
            title: 'Payload Extraction',
            desc: 'Recover and decrypt hidden payloads from suspected Stego files. Works with images, audio, PDF and DOCX carriers.',
            link: '/extract',
            linkText: 'Extract Payload',
            color: '#ff3366',
        },
        {
            icon: 'fa-info-circle',
            title: 'How It Works',
            desc: 'Understand the science behind Steganography, LSB injection, entropy analysis, and our ensemble ML pipeline.',
            link: '/about',
            linkText: 'Learn More',
            color: '#ffbd2e',
        },
        {
            icon: 'fa-brain',
            title: '⚡ XAI Explainability',
            desc: 'Grad-CAM heatmaps for images, SHAP for PDF & DOCX, and LIME for audio — see exactly WHY the model flagged a file.',
            link: '/explain',
            linkText: 'Try XAI Analysis',
            color: '#ffbd2e',
        },
    ];

    const stats = [
        { label: 'Analysis Methods', value: analyzeCount, suffix: '+', icon: 'fa-brain' },
        { label: 'Embedding Techniques', value: embedCount, suffix: '', icon: 'fa-code-branch' },
        { label: 'File Formats', value: supportedCount, suffix: '', icon: 'fa-files' },
        { label: 'ML Models Ensemble', value: modelCount, suffix: '', icon: 'fa-robot' },
    ];

    return (
        <div style={{ maxWidth: '900px', margin: '0 auto' }}>
            {/* Hero Banner */}
            <div style={{ textAlign: 'center', marginBottom: '50px', animation: 'fadeUp 0.6s ease' }}>
                <div style={{
                    display: 'inline-flex', alignItems: 'center', gap: '12px',
                    marginBottom: '24px',
                    padding: '10px 24px', borderRadius: '40px',
                    background: 'rgba(0, 225, 255, 0.08)',
                    border: '1px solid rgba(0, 225, 255, 0.2)',
                }}>
                    <i className="fa-solid fa-shield-halved" style={{ color: 'var(--primary-color)', fontSize: '18px' }}></i>
                    <span style={{ color: 'var(--primary-color)', fontWeight: 600, letterSpacing: '1px', fontSize: '13px' }}>STEGOGUARD PLATFORM</span>
                </div>
                <h1 style={{
                    fontFamily: "'Outfit', sans-serif",
                    fontSize: '48px',
                    fontWeight: 800,
                    lineHeight: 1.15,
                    marginBottom: '20px',
                    background: 'linear-gradient(135deg, #ffffff 0%, var(--primary-color) 100%)',
                    WebkitBackgroundClip: 'text',
                    WebkitTextFillColor: 'transparent',
                    backgroundClip: 'text',
                }}>
                    Detect. Embed. Extract.
                </h1>
                <p style={{ color: 'var(--text-muted)', fontSize: '17px', lineHeight: 1.7, maxWidth: '580px', margin: '0 auto 32px auto' }}>
                    A unified Steganography Intelligence Platform powered by Deep Learning and ensemble ML models — for forensic analysis, secure covert communication, and payload recovery.
                </p>
                <div style={{ display: 'flex', gap: '14px', justifyContent: 'center', flexWrap: 'wrap' }}>
                    <NavLink to="/" style={{
                        padding: '14px 28px',
                        background: 'linear-gradient(90deg, var(--primary-color), #00ffaa)',
                        color: '#000', fontWeight: 800, borderRadius: '12px',
                        textDecoration: 'none', fontSize: '15px',
                        boxShadow: '0 8px 25px var(--primary-glow)',
                        transition: 'transform 0.2s ease',
                    }}>
                        <i className="fa-solid fa-microscope" style={{ marginRight: '8px' }}></i>Start Analysis
                    </NavLink>
                    <NavLink to="/about" style={{
                        padding: '14px 28px',
                        background: 'rgba(255,255,255,0.05)',
                        color: 'var(--text-main)', fontWeight: 600, borderRadius: '12px',
                        textDecoration: 'none', fontSize: '15px',
                        border: '1px solid rgba(255,255,255,0.1)',
                    }}>
                        <i className="fa-solid fa-book" style={{ marginRight: '8px' }}></i>Learn More
                    </NavLink>
                </div>
            </div>

            {/* Stats Grid */}
            <div style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(4, 1fr)',
                gap: '16px',
                marginBottom: '40px',
            }}>
                {stats.map((s, i) => (
                    <div key={i} style={{
                        background: 'var(--card-bg)',
                        backdropFilter: 'blur(24px)',
                        border: '1px solid var(--card-border)',
                        borderRadius: '18px',
                        padding: '24px 16px',
                        textAlign: 'center',
                        boxShadow: '0 10px 30px rgba(0,0,0,0.3)',
                        animation: `fadeUp 0.5s ease ${i * 0.1}s both`,
                    }}>
                        <i className={`fa-solid ${s.icon}`} style={{ fontSize: '24px', color: 'var(--primary-color)', marginBottom: '10px', display: 'block' }}></i>
                        <div style={{ fontFamily: "'Outfit', sans-serif", fontSize: '36px', fontWeight: 800, color: 'var(--primary-color)' }}>
                            {s.value}{s.suffix}
                        </div>
                        <div style={{ fontSize: '12px', color: 'var(--text-muted)', marginTop: '4px', fontWeight: 500 }}>{s.label}</div>
                    </div>
                ))}
            </div>

            {/* Feature Cards Grid */}
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '20px' }}>
                {features.map((f, i) => (
                    <div key={i} style={{
                        background: 'var(--card-bg)',
                        backdropFilter: 'blur(24px)',
                        border: '1px solid var(--card-border)',
                        borderRadius: '24px',
                        padding: '32px',
                        boxShadow: '0 20px 50px rgba(0, 0, 0, 0.4)',
                        animation: `fadeUp 0.5s ease ${0.1 + i * 0.1}s both`,
                        display: 'flex',
                        flexDirection: 'column',
                        gap: '12px',
                    }}>
                        <div style={{
                            width: '52px', height: '52px', borderRadius: '14px',
                            background: `${f.color}18`,
                            border: `1px solid ${f.color}30`,
                            display: 'flex', alignItems: 'center', justifyContent: 'center',
                        }}>
                            <i className={`fa-solid ${f.icon}`} style={{ color: f.color, fontSize: '22px' }}></i>
                        </div>
                        <h3 style={{ margin: 0, fontFamily: "'Outfit', sans-serif", fontSize: '20px', fontWeight: 700 }}>{f.title}</h3>
                        <p style={{ margin: 0, color: 'var(--text-muted)', fontSize: '14px', lineHeight: 1.65 }}>{f.desc}</p>
                        <NavLink to={f.link} style={{
                            display: 'inline-flex', alignItems: 'center', gap: '6px',
                            color: f.color, fontWeight: 600, fontSize: '14px', textDecoration: 'none',
                            marginTop: '4px',
                        }}>
                            {f.linkText} <i className="fa-solid fa-arrow-right" style={{ fontSize: '12px' }}></i>
                        </NavLink>
                    </div>
                ))}
            </div>
        </div>
    );
};

export default Dashboard;
