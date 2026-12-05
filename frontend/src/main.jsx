import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import "./index.css";
import "./workspace-polish.css";
import "./nova-redesign.css";

class NovaStartupBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { failed: false };
  }
  static getDerivedStateFromError() {
    return { failed: true };
  }
  componentDidCatch(error) {
    console.error("NOVA application startup failed:", error);
  }
  render() {
    if (this.state.failed) {
      return (
        <main dir="rtl" style={{ minHeight: "100vh", display: "grid", placeItems: "center", padding: 24, background: "#f3f6fb", color: "#17233b", fontFamily: "Cairo, sans-serif" }}>
          <section style={{ width: "min(100%, 520px)", padding: 28, borderRadius: 16, background: "#fff", border: "1px solid #dbe3ef", textAlign: "center" }}>
            <h1 style={{ marginTop: 0 }}>تعذر تحميل واجهة NOVA</h1>
            <p>حدث خطأ أثناء تشغيل الواجهة. أعد تحميل الصفحة؛ وإذا استمرت المشكلة فسيظهر هذا التنبيه بدلاً من الصفحة البيضاء.</p>
            <button type="button" onClick={() => window.location.reload()} style={{ minHeight: 44, padding: "0 22px", border: 0, borderRadius: 9, background: "#2563eb", color: "#fff", font: "inherit", cursor: "pointer" }}>إعادة تحميل الصفحة</button>
          </section>
        </main>
      );
    }
    return this.props.children;
  }
}

const rootElement = document.getElementById("root");
if (!rootElement) {
  document.body.textContent = "NOVA startup error: root element not found.";
} else {
  ReactDOM.createRoot(rootElement).render(
    <React.StrictMode>
      <NovaStartupBoundary>
        <App />
      </NovaStartupBoundary>
    </React.StrictMode>
  );
}
