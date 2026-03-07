import React, { useState } from 'react';

const Section: React.FC<{ icon: string; title: string; color?: string; children: React.ReactNode }> = ({ icon, title, color = 'var(--primary-color)', children }) => (
    <div style={{
        background: 'var(--card-bg)',
        backdropFilter: 'blur(24px)',
        border: '1px solid var(--card-border)',
        borderRadius: '24px',
        padding: '36px',
        marginBottom: '24px',
        boxShadow: '0 20px 50px rgba(0,0,0,0.4)',
        animation: 'fadeUp 0.6s ease',
    }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '14px', marginBottom: '20px' }}>
            <div style={{
                width: '44px', height: '44px', borderRadius: '12px',
                background: `${color}18`, border: `1px solid ${color}30`,
                display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0
            }}>
                <i className={`fa-solid ${icon}`} style={{ color, fontSize: '18px' }}></i>
            </div>
            <h2 style={{ margin: 0, fontFamily: "'Outfit', sans-serif", fontSize: '22px', fontWeight: 700 }}>{title}</h2>
        </div>
        {children}
    </div>
);

const Badge: React.FC<{ label: string; color?: string }> = ({ label, color = 'var(--primary-color)' }) => (
    <span style={{
        display: 'inline-block', padding: '4px 12px', borderRadius: '20px',
        background: `${color}15`, border: `1px solid ${color}30`,
        color, fontSize: '12px', fontWeight: 600, margin: '4px 4px 0 0',
    }}>{label}</span>
);

const FAQ: React.FC<{ q: string; a: string }> = ({ q, a }) => {
    const [open, setOpen] = useState(false);
    return (
        <div style={{
            border: '1px solid var(--card-border)',
            borderRadius: '12px', overflow: 'hidden', marginBottom: '10px',
        }}>
            <button
                onClick={() => setOpen(!open)}
                style={{
                    width: '100%', background: 'rgba(255,255,255,0.03)', border: 'none',
                    padding: '16px 20px', textAlign: 'left', cursor: 'pointer',
                    display: 'flex', justifyContent: 'space-between', alignItems: 'center',
                    color: 'var(--text-main)', fontFamily: "'Inter', sans-serif", fontSize: '14px', fontWeight: 600,
                }}
            >
                {q}
                <i className={`fa-solid ${open ? 'fa-chevron-up' : 'fa-chevron-down'}`} style={{ color: 'var(--text-muted)', fontSize: '12px', flexShrink: 0 }}></i>
            </button>
            {open && (
                <div style={{ padding: '0 20px 16px 20px', color: 'var(--text-muted)', fontSize: '14px', lineHeight: 1.7, borderTop: '1px solid var(--card-border)' }}>
                    {a}
                </div>
            )}
        </div>
    );
};

const About: React.FC = () => {
    const imageSteps = [
        { step: '01', title: 'Static CNN Analysis', desc: 'A custom HighPassLayer + ResidualBlock network extracts noise floor artifacts invisible to humans.', icon: 'fa-eye' },
        { step: '02', title: 'Dynamic Payload Simulation', desc: 'If static analysis is uncertain, the system simulates runtime behavior — DNS queries, file I/O, registry writes.', icon: 'fa-terminal' },
        { step: '03', title: 'Ensemble Verdict', desc: 'Both analyses vote using a confidence threshold (0.8 / 0.2) to produce a final STEGO/CLEAN verdict.', icon: 'fa-gavel' },
    ];

    const methods = [
        { name: 'Sequential LSB', desc: 'Encodes each bit of the message sequentially into the Least Significant Bit of every pixel channel.', tag: 'Fast' },
        { name: '2-Bit LSB', desc: 'Uses the two least significant bits per channel — doubles capacity but increases distortion.', tag: 'High Capacity' },
        { name: 'Red Channel LSB', desc: 'Restricts embedding to the red channel only for a stealthier insertion profile.', tag: 'Stealthy' },
        { name: 'Random LSB', desc: 'Uses a seeded PRNG to scatter payload bits across non-contiguous pixels — significantly harder to detect.', tag: 'Cryptographic' },
    ];

    return (
        <div style={{ maxWidth: '750px', margin: '0 auto' }}>
            <div style={{ textAlign: 'center', marginBottom: '40px', animation: 'fadeUp 0.6s ease' }}>
                <h1 style={{
                    fontFamily: "'Outfit', sans-serif", fontSize: '40px', fontWeight: 800, marginBottom: '14px',
                    background: 'linear-gradient(135deg, #ffffff 0%, var(--primary-color) 100%)',
                    WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent', backgroundClip: 'text',
                }}>How StegoGuard Works</h1>
                <p style={{ color: 'var(--text-muted)', fontSize: '16px', lineHeight: 1.7 }}>
                    An end-to-end deep learning & classical ML pipeline for steganography detection and covert communication.
                </p>
            </div>

            {/* Image Detection Pipeline */}
            <Section icon="fa-diagram-project" title="Image Detection Pipeline" color="var(--primary-color)">
                <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
                    {imageSteps.map((s) => (
                        <div key={s.step} style={{ display: 'flex', gap: '16px', alignItems: 'flex-start' }}>
                            <div style={{
                                flexShrink: 0, width: '36px', height: '36px', borderRadius: '10px',
                                background: 'rgba(0,225,255,0.12)', border: '1px solid rgba(0,225,255,0.2)',
                                display: 'flex', alignItems: 'center', justifyContent: 'center',
                                fontFamily: "'Outfit', sans-serif", fontWeight: 800, fontSize: '12px', color: 'var(--primary-color)',
                            }}>{s.step}</div>
                            <div>
                                <div style={{ fontWeight: 700, marginBottom: '4px', display: 'flex', gap: '8px', alignItems: 'center' }}>
                                    <i className={`fa-solid ${s.icon}`} style={{ color: 'var(--primary-color)' }}></i> {s.title}
                                </div>
                                <div style={{ color: 'var(--text-muted)', fontSize: '14px', lineHeight: 1.6 }}>{s.desc}</div>
                            </div>
                        </div>
                    ))}
                </div>
            </Section>

            {/* Embedding Techniques */}
            <Section icon="fa-lock" title="Steganography Embedding Methods" color="#1d5dff">
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '14px' }}>
                    {methods.map((m) => (
                        <div key={m.name} style={{
                            background: 'rgba(255,255,255,0.02)', borderRadius: '14px',
                            border: '1px solid rgba(255,255,255,0.06)', padding: '16px',
                        }}>
                            <div style={{ fontWeight: 700, marginBottom: '6px', fontSize: '14px' }}>
                                {m.name} <Badge label={m.tag} color="#1d5dff" />
                            </div>
                            <div style={{ color: 'var(--text-muted)', fontSize: '13px', lineHeight: 1.6 }}>{m.desc}</div>
                        </div>
                    ))}
                </div>
                <div style={{ marginTop: '20px' }}>
                    <div style={{ color: 'var(--text-muted)', fontSize: '13px', marginBottom: '8px', fontWeight: 600 }}>Also supports:</div>
                    <Badge label="Audio LSB (.wav)" color="#1d5dff" />
                    <Badge label="PDF Metadata Injection" color="#1d5dff" />
                    <Badge label="Password Protection (XOR)" color="#1d5dff" />
                    <Badge label="EOF Markers" color="#1d5dff" />
                </div>
            </Section>

            {/* Audio & PDF Models */}
            <Section icon="fa-robot" title="Ensemble ML Models (Audio & PDF)" color="#ff3366">
                <div style={{ color: 'var(--text-muted)', fontSize: '14px', lineHeight: 1.8, marginBottom: '16px' }}>
                    Audio detection uses a Random Forest classifier trained on 20 MFCC (Mel-Frequency Cepstral Coefficient) features extracted by <strong style={{ color: 'var(--text-main)' }}>librosa</strong>.
                    PDF detection uses a three-model ensemble (RF, SVM, XGBoost) trained on 22 structural, syntactic, and entropic features.
                </div>
                <div style={{ display: 'flex', flexWrap: 'wrap' }}>
                    <Badge label="Random Forest" color="#ff3366" />
                    <Badge label="Support Vector Machine" color="#ff3366" />
                    <Badge label="XGBoost" color="#ff3366" />
                    <Badge label="20 MFCC Features" color="#ff3366" />
                    <Badge label="22 PDF Structural Features" color="#ff3366" />
                    <Badge label="Entropy Analysis" color="#ff3366" />
                    <Badge label="Stream Length Metrics" color="#ff3366" />
                </div>
            </Section>

            {/* FAQ */}
            <Section icon="fa-circle-question" title="Frequently Asked Questions" color="#ffbd2e">
                <FAQ
                    q="Is my uploaded file stored permanently?"
                    a="Files are saved temporarily in the 'uploads/' folder for processing only. There is no long-term storage, and you can clear them manually. The app does not send your files to any third-party service."
                />
                <FAQ
                    q="What formats are supported for embedding?"
                    a="Image: Any raster format (PNG recommended). Audio: WAV uncompressed files only. PDF: Any valid PDF document."
                />
                <FAQ
                    q="How secure is the password-based encryption?"
                    a="Passwords are used to prefix the hidden message payload before encoding. The security relies on the password being unknown to an adversary — it is a form of symmetric obfuscation rather than AES-grade encryption."
                />
                <FAQ
                    q="What is the message capacity per file?"
                    a="For images, capacity is roughly (width × height × 3) / 8 characters. A typical 512×512 image can hold ~98,000 characters. Audio LSB capacity = (sample count × sample_width) / 8 bytes. PDF capacity is limited by metadata field lengths."
                />
            </Section>
        </div>
    );
};

export default About;
