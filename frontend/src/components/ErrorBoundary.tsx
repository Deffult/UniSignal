import { Component, type ErrorInfo, type ReactNode } from "react";

/** Without this, one rendering error leaves the student with a blank white page. Sits outside the i18n provider on
 * purpose (it must work even if that crashes), so it shows both languages. */
export default class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidCatch(error: Error, info: ErrorInfo) { console.error(error, info.componentStack); }
  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div role="alert" className="mx-auto max-w-md p-6 text-center">
        <h1 className="text-lg font-bold">Something went wrong · حدث خطأ ما</h1>
        <p className="mt-2 text-sm text-slate-600">Nothing you submitted was lost. · لم يضِع أي شيء أرسلته.</p>
        <button className="mt-4 rounded bg-indigo-600 px-4 py-2 text-sm font-semibold text-white" onClick={() => { location.hash = "#/"; location.reload(); }}>Reload · إعادة التحميل</button>
      </div>
    );
  }
}
