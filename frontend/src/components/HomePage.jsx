import React, { useEffect, useRef, useState } from 'react';
import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import {
  Activity,
  ArrowRight,
  BarChart3,
  CalendarClock,
  CheckCircle2,
  Database,
  Layers,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  UtensilsCrossed,
} from 'lucide-react';

gsap.registerPlugin(ScrollTrigger);

const HOVER_LINES = [
  'Every meal service starts with the right cooking target.',
  'By comparing past meal counts across several checks,',
  'spotting when popular dishes might sell out early,',
  'and respecting your kitchen freshness and storage rules,',
  'your team stops guessing before cooking even begins.',
];

const WORKFLOW_STEPS = [
  {
    step: '01',
    tag: 'Your Kitchen Data',
    title: 'Connect Your Canteen Records',
    desc: 'Sign in with Google to open your saved records, upload a daily sales sheet in seconds, or build a fresh menu schedule based on how many people eat at your canteen.',
    points: ['Saved records tied to your account', 'Simple spreadsheet upload', 'Ready-made menu templates'],
  },
  {
    step: '02',
    tag: 'Smart Meal Forecast',
    title: 'Get Clear Daily Cooking Plans',
    desc: 'Multiple planning checks review past meal sales, busy event days, and days when dishes ran out early — combining the best estimates into one reliable number.',
    points: ['Combines several forecast checks', 'Safe low-to-high range per dish', 'Early sell-out warning score'],
  },
  {
    step: '03',
    tag: 'Ready for the Kitchen',
    title: 'Review, Adjust & Save Reports',
    desc: 'See exact whole-tray cooking amounts within your freshness and oven limits, make quick manager adjustments anytime, and download clean summary reports.',
    points: ['Respects freshness & kitchen limits', 'Compare waste vs. shortage cost', 'Download PDF & slide summaries'],
  },
];

export default function HomePage({ onGoPredict, onOpenAuth, user }) {
  const rootRef = useRef(null);
  const [hoveredLine, setHoveredLine] = useState(0);

  useEffect(() => {
    const mm = gsap.matchMedia();
    const ctx = gsap.context(() => {
      mm.add('(prefers-reduced-motion: no-preference)', () => {
        // 1. Top Scroll Progress Bar
        gsap.to('.scroll-progress-bar', {
          scaleX: 1,
          ease: 'none',
          scrollTrigger: {
            trigger: rootRef.current,
            start: 'top top',
            end: 'bottom bottom',
            scrub: true,
          },
        });

        // 2. Hero Entrance Stagger
        gsap.from('.hero-word', {
          opacity: 0,
          y: 28,
          rotateX: -20,
          duration: 0.7,
          stagger: 0.05,
          ease: 'expo.out',
        });

        gsap.from('.hero-fade', {
          opacity: 0,
          y: 20,
          duration: 0.65,
          delay: 0.25,
          stagger: 0.1,
          ease: 'power3.out',
        });

        // 3. Parallax Depth on Hero Photo & Floating Cards
        gsap.to('.hero-parallax-img', {
          yPercent: -10,
          scale: 1.05,
          ease: 'none',
          scrollTrigger: {
            trigger: '.hero-wrap',
            start: 'top top',
            end: 'bottom top',
            scrub: 0.8,
          },
        });

        gsap.to('.parallax-float-top', {
          y: -30,
          ease: 'none',
          scrollTrigger: {
            trigger: '.hero-wrap',
            start: 'top top',
            end: 'bottom top',
            scrub: 0.6,
          },
        });

        gsap.to('.parallax-float-badge', {
          y: 28,
          ease: 'none',
          scrollTrigger: {
            trigger: '.hero-wrap',
            start: 'top top',
            end: 'bottom top',
            scrub: 0.6,
          },
        });

        // 4. Hover-Line Section Entrance
        gsap.from('.hover-bold-line', {
          opacity: 0,
          x: -24,
          duration: 0.55,
          stagger: 0.08,
          ease: 'power2.out',
          scrollTrigger: {
            trigger: '.hover-lines-section',
            start: 'top 80%',
            toggleActions: 'play none none reverse',
          },
        });

        // 5. Ensemble Decision Engine — Rich Multi-Element Animations
        gsap.from('.ensemble-header-el', {
          opacity: 0,
          y: 26,
          duration: 0.6,
          stagger: 0.1,
          ease: 'power3.out',
          scrollTrigger: {
            trigger: '#intelligence',
            start: 'top 78%',
            toggleActions: 'play none none reverse',
          },
        });

        gsap.from('.ensemble-card', {
          opacity: 0,
          x: -36,
          scale: 0.96,
          duration: 0.65,
          stagger: 0.14,
          ease: 'back.out(1.2)',
          scrollTrigger: {
            trigger: '.ensemble-cards-col',
            start: 'top 82%',
            toggleActions: 'play none none reverse',
          },
        });

        gsap.fromTo(
          '.ensemble-dashboard-frame',
          { opacity: 0, x: 48, rotateY: -10, scale: 0.92 },
          {
            opacity: 1,
            x: 0,
            rotateY: 0,
            scale: 1,
            duration: 0.85,
            ease: 'power3.out',
            scrollTrigger: {
              trigger: '#intelligence',
              start: 'top 76%',
              toggleActions: 'play none none reverse',
            },
          }
        );

        // Gentle continuous float on the dashboard card after reveal
        gsap.to('.ensemble-dashboard-frame', {
          y: -8,
          duration: 2.6,
          repeat: -1,
          yoyo: true,
          ease: 'sine.inOut',
        });

        // 6. Constrained Analytics Section Parallax (Zero Overflow)
        gsap.fromTo(
          '.analytics-parallax-card',
          { y: 14, opacity: 0.85 },
          {
            y: -14,
            opacity: 1,
            ease: 'none',
            scrollTrigger: {
              trigger: '.analytics-section',
              start: 'top bottom',
              end: 'bottom top',
              scrub: 0.7,
            },
          }
        );

        gsap.fromTo(
          '.target-spin-badge',
          { rotate: -18, scale: 0.9 },
          {
            rotate: 12,
            scale: 1.04,
            ease: 'none',
            scrollTrigger: {
              trigger: '.analytics-section',
              start: 'top bottom',
              end: 'bottom top',
              scrub: 0.7,
            },
          }
        );

        gsap.from('.analytics-stagger', {
          opacity: 0,
          y: 26,
          duration: 0.6,
          stagger: 0.1,
          ease: 'power2.out',
          scrollTrigger: {
            trigger: '.analytics-section',
            start: 'top 78%',
            toggleActions: 'play none none reverse',
          },
        });
      });

      // 7. Full-Width Upward-Scrolling Workflow Panels (Light Theme)
      mm.add('(prefers-reduced-motion: no-preference)', () => {
        const fill = document.querySelector('.workflow-progress-fill');
        if (fill) {
          gsap.fromTo(
            fill,
            { scaleX: 0.12 },
            {
              scaleX: 1,
              ease: 'none',
              scrollTrigger: {
                trigger: '.workflow-vertical-stack',
                start: 'top 78%',
                end: 'bottom 65%',
                scrub: 0.6,
              },
            }
          );
        }

        gsap.utils.toArray('.workflow-panel').forEach((panel) => {
          gsap.fromTo(
            panel,
            { y: 72, opacity: 0.25, scale: 0.97 },
            {
              y: 0,
              opacity: 1,
              scale: 1,
              ease: 'none',
              scrollTrigger: {
                trigger: panel,
                start: 'top 92%',
                end: 'top 48%',
                scrub: 0.65,
              },
            }
          );
        });
      });
    }, rootRef);

    return () => {
      ctx.revert();
      mm.revert();
    };
  }, []);

  const heroWords = ['Prepare', 'exact', 'canteen', 'meals.', 'Cut', 'waste', 'without', 'stock-outs.'];

  return (
    <div ref={rootRef}>
      <div className="scroll-progress-bar" aria-hidden="true" />

      {/* SECTION 1: HERO WITH PARALLAX CANTEEN PHOTOGRAPHY */}
      <section id="overview" className="hero-wrap">
        <div className="container">
          <div className="hero-grid">
            <div>
              <div className="hero-tag hero-fade">
                <Sparkles size={14} /> Daily Kitchen &amp; Meal Planning
              </div>
              <h1 className="hero-title">
                {heroWords.map((word, idx) => (
                  <span
                    key={idx}
                    className={`hero-word ${word === 'exact' || word === 'waste' ? 'hero-highlight' : ''}`}
                  >
                    {word}
                  </span>
                ))}
              </h1>
              <p className="hero-subtitle hero-fade">
                Smart Canteen Planner helps kitchen managers decide exactly how much food to
                prepare for each meal — cutting down leftovers while keeping popular dishes in stock.
              </p>
              <div className="hero-cta-row hero-fade">
                <button className="btn btn-primary btn-lg" onClick={onGoPredict}>
                  Launch Predictor <ArrowRight size={18} />
                </button>
                {!user && (
                  <button className="btn btn-dark btn-lg" onClick={onOpenAuth}>
                    Sign In with Google
                  </button>
                )}
              </div>
            </div>

            <div className="hero-visual-stack hero-fade">
              <div className="parallax-frame">
                <img
                  src="/images/canteen-service.jpg"
                  alt="Campus canteen meal counter serving freshly prepared food"
                  className="hero-parallax-img"
                />
              </div>

              <div className="parallax-float-top">
                <TrendingUp size={16} color="#FACC15" />
                <span>Combined Smart Plan Ready</span>
              </div>

              <div className="parallax-float-badge">
                <img
                  src="/images/target-precision.png"
                  alt="Accurate daily cooking target"
                  style={{ width: 42, height: 42, objectFit: 'contain' }}
                />
                <div>
                  <div style={{ fontWeight: 800, fontSize: '0.92rem', color: '#09090B' }}>
                    Balanced Cooking Targets
                  </div>
                  <div style={{ fontSize: '0.78rem', color: '#52525B' }}>
                    Avoids food waste &amp; empty trays
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* PERPETUAL MOTION TICKER */}
      <div className="marquee-strip" aria-hidden="true">
        <div className="marquee-track">
          {[
            'Daily Meal Forecasts',
            'Early Sell-Out Warnings',
            'Cost-Balanced Cooking Plans',
            'Freshness & Storage Rules',
            'Quick Manager Adjustments',
            'Saved Account History',
            'Daily Meal Forecasts',
            'Early Sell-Out Warnings',
            'Cost-Balanced Cooking Plans',
            'Freshness & Storage Rules',
            'Quick Manager Adjustments',
            'Saved Account History',
          ].map((label, i) => (
            <span key={i} className="marquee-item">
              <span className="marquee-dot" />
              {label}
            </span>
          ))}
        </div>
      </div>

      {/* SECTION 2: CURSOR-HOVER LINE-BY-LINE BOLD STATEMENT */}
      <section className="section hover-lines-section" style={{ borderBottom: '1px solid var(--border)' }}>
        <div className="container">
          <div style={{ textAlign: 'center', marginBottom: '2rem' }}>
            <span className="pill pill-yellow">Simple Kitchen Planning</span>
          </div>
          <div className="hover-lines-wrap">
            {HOVER_LINES.map((line, idx) => (
              <div
                key={idx}
                className={`hover-bold-line ${hoveredLine === idx ? 'is-active' : ''}`}
                onMouseEnter={() => setHoveredLine(idx)}
              >
                {line}
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* SECTION 3: ENSEMBLE DECISION ENGINE WITH MULTI-ELEMENT MOTION */}
      <section id="intelligence" className="section section-muted">
        <div className="container">
          <div className="media-split">
            <div className="ensemble-cards-col">
              <span className="pill pill-dark ensemble-header-el" style={{ marginBottom: '0.9rem' }}>
                Combined Smart Planning
              </span>
              <h2 className="section-heading ensemble-header-el">
                Multiple Forecast Checks Combined Into One Clear Plan
              </h2>
              <p className="section-lead ensemble-header-el" style={{ marginBottom: '1.5rem' }}>
                Instead of relying on a single guess, the planner compares several demand checks
                together and warns you early when a popular dish could run short.
              </p>

              <div style={{ display: 'grid', gap: '1rem' }}>
                <div className="ensemble-card">
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', fontWeight: 700 }}>
                    <span className="ensemble-icon-box">
                      <Layers size={18} color="#09090B" />
                    </span>
                    <span>Best-Fit Combined Plan</span>
                  </div>
                  <p style={{ margin: '0.5rem 0 0', fontSize: '0.88rem', color: 'var(--ink-secondary)' }}>
                    Each planning check is tested against your recent days so the most accurate
                    estimates automatically carry the most weight.
                  </p>
                </div>

                <div className="ensemble-card">
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', fontWeight: 700 }}>
                    <span className="ensemble-icon-box">
                      <ShieldCheck size={18} color="#09090B" />
                    </span>
                    <span>Sell-Out &amp; Freshness Safety Rules</span>
                  </div>
                  <p style={{ margin: '0.5rem 0 0', fontSize: '0.88rem', color: 'var(--ink-secondary)' }}>
                    Days when food ran out early are treated as missed demand rather than slow days,
                    while every suggested count respects your storage and kitchen capacity.
                  </p>
                </div>

                <div className="ensemble-card">
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', fontWeight: 700 }}>
                    <span className="ensemble-icon-box">
                      <Activity size={18} color="#09090B" />
                    </span>
                    <span>Early Sell-Out Risk Alert</span>
                  </div>
                  <p style={{ margin: '0.5rem 0 0', fontSize: '0.88rem', color: 'var(--ink-secondary)' }}>
                    Every menu item gets a clear sell-out risk score so your kitchen team knows when
                    to cook an extra safety tray on busy days.
                  </p>
                </div>
              </div>
            </div>

            <div className="ensemble-dashboard-frame" style={{ perspective: '1000px' }}>
              <div className="showcase-img-card">
                <img
                  src="/images/quality-dashboard.jpg"
                  alt="Food quality assessment and operational reporting dashboard"
                />
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* SECTION 4: ANALYTICS & MEAL-SLOT ACCURACY (FITS CLEANLY IN VIEWPORT) */}
      <section id="analytics" className="section analytics-section">
        <div className="container">
          <div className="media-split">
            <div className="analytics-parallax-card" style={{ position: 'relative' }}>
              <div className="showcase-img-card">
                <img
                  src="/images/demand-bars.jpg"
                  alt="Multi-item demand comparison across categories"
                />
              </div>
              <div
                className="target-spin-badge"
                style={{
                  position: 'absolute',
                  top: 14,
                  right: 14,
                  background: '#FFFFFF',
                  border: '2px solid #09090B',
                  borderRadius: '14px',
                  padding: '0.5rem',
                  boxShadow: '5px 5px 0 #FACC15',
                }}
              >
                <img
                  src="/images/target-precision.png"
                  alt="Target accuracy indicator"
                  style={{ width: 42, height: 42, objectFit: 'contain', display: 'block' }}
                />
              </div>
            </div>

            <div>
              <span className="pill pill-yellow analytics-stagger" style={{ marginBottom: '0.9rem' }}>
                Clear Charts &amp; Cost Savings
              </span>
              <h2 className="section-heading analytics-stagger">
                Easy-to-Read Trends for Every Meal and Cost Choice
              </h2>
              <p className="section-lead analytics-stagger" style={{ marginBottom: '1.5rem' }}>
                See past sales beside leftover waste, and compare how different cooking targets
                affect food waste and missed customer orders before locking your menu plan.
              </p>

              <div className="grid-2">
                <div className="card card-interactive analytics-stagger">
                  <BarChart3 size={20} color="#09090B" />
                  <h4 style={{ margin: '0.6rem 0 0.25rem' }}>Expected Low–High Range</h4>
                  <p style={{ margin: 0, fontSize: '0.84rem', color: 'var(--ink-secondary)' }}>
                    Every dish estimate includes a practical minimum and maximum range based on recent busy and quiet days.
                  </p>
                </div>
                <div className="card card-interactive analytics-stagger">
                  <CalendarClock size={20} color="#09090B" />
                  <h4 style={{ margin: '0.6rem 0 0.25rem' }}>Event &amp; Holiday Adjustments</h4>
                  <p style={{ margin: 0, fontSize: '0.84rem', color: 'var(--ink-secondary)' }}>
                    Preview how special events, rainy days, or sudden cancellations change what you should cook.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* SECTION 5: FULL-WIDTH HORIZONTAL SCROLL OPERATIONAL WORKFLOW (LIGHT THEME ONLY) */}
      <section id="workflow" className="workflow-section">
        <div className="container" style={{ marginBottom: '1.5rem' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', flexWrap: 'wrap', gap: '1rem', marginBottom: '1.25rem' }}>
            <div>
              <span className="pill pill-yellow" style={{ marginBottom: '0.7rem' }}>
                Simple 3-Step Workflow
              </span>
              <h2 className="section-heading" style={{ marginBottom: '0.35rem' }}>
                From Daily Sales Notes to Confident Kitchen Prep
              </h2>
              <p style={{ margin: 0, color: 'var(--ink-secondary)', fontSize: '0.98rem' }}>
                Scroll to step through how your kitchen prepares smarter every day.
              </p>
            </div>
            <button className="btn btn-primary" onClick={onGoPredict}>
              Open Meal Predictor <ArrowRight size={16} />
            </button>
          </div>

          <div className="workflow-progress-track">
            <div className="workflow-progress-fill" />
          </div>

          <div className="workflow-vertical-stack">
            {WORKFLOW_STEPS.map((item) => (
              <div key={item.step} className="workflow-panel">
                <div className="workflow-step-badge">
                  <span className="mono" style={{ fontSize: '2.1rem', lineHeight: 1 }}>
                    {item.step}
                  </span>
                  <span style={{ fontSize: '0.72rem', textTransform: 'uppercase', letterSpacing: '0.06em', marginTop: 6 }}>
                    Stage
                  </span>
                </div>

                <div>
                  <span className="pill pill-dark" style={{ marginBottom: '0.65rem' }}>
                    {item.tag}
                  </span>
                  <h3 style={{ margin: '0 0 0.55rem', fontSize: '1.55rem', fontWeight: 800, color: '#09090B' }}>
                    {item.title}
                  </h3>
                  <p style={{ margin: '0 0 1.1rem', fontSize: '1rem', color: 'var(--ink-secondary)', maxWidth: '68ch' }}>
                    {item.desc}
                  </p>
                  <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
                    {item.points.map((pt, idx) => (
                      <span
                        key={idx}
                        style={{
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '0.4rem',
                          background: 'var(--bg-subtle)',
                          border: '1px solid var(--border)',
                          padding: '0.38rem 0.78rem',
                          borderRadius: '999px',
                          fontSize: '0.84rem',
                          fontWeight: 600,
                          color: '#09090B',
                        }}
                      >
                        <CheckCircle2 size={14} color="#EAB308" /> {pt}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* SECTION 6: DARK PRODUCTION FOOTER */}
      <footer className="site-footer">
        <div className="container">
          <div className="footer-grid">
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '0.9rem' }}>
                <span className="brand-mark">
                  <UtensilsCrossed size={18} />
                </span>
                <strong style={{ fontSize: '1.08rem', color: '#FFFFFF' }}>
                  Smart Canteen Food Waste Planner
                </strong>
              </div>
              <p style={{ margin: 0, fontSize: '0.88rem', color: '#A1A1AA', maxWidth: '38ch' }}>
                Practical meal planning, sell-out alerts, and cost-balanced kitchen preparation
                built for everyday food-service teams.
              </p>
            </div>

            <div>
              <h4 className="footer-heading">Platform</h4>
              <a className="footer-link" href="#overview">Overview</a>
              <a className="footer-link" href="#intelligence">How It Plans</a>
              <a className="footer-link" href="#analytics">Visual Reports</a>
              <a className="footer-link" href="#workflow">Workflow</a>
            </div>

            <div>
              <h4 className="footer-heading">Workspace</h4>
              <button className="footer-link" onClick={onGoPredict}>Launch Predictor</button>
              <button className="footer-link" onClick={onOpenAuth}>Account Sign In</button>
              <a className="footer-link" href="/api/deliverables/Smart_Canteen_Food_Waste_Planner_Report.pdf" download>
                Executive Report (PDF)
              </a>
              <a className="footer-link" href="/api/deliverables/Smart_Canteen_Food_Waste_Planner_Presentation.pptx" download>
                Presentation Deck
              </a>
            </div>

            <div>
              <h4 className="footer-heading">Project Attribution</h4>
              <div style={{ fontSize: '0.9rem', color: '#E4E4E7', fontWeight: 600 }}>
                Kishor Bala G
              </div>
              <div style={{ fontSize: '0.86rem', color: '#A1A1AA', marginTop: '0.25rem' }}>
                Jansons Institute of Technology
              </div>
            </div>
          </div>

          <div className="footer-bottom">
            <span>© {new Date().getFullYear()} Smart Canteen Food Waste Planner. All rights reserved.</span>
            <span>Kitchen Planning Assistant — Final cooking decisions stay in your hands.</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
