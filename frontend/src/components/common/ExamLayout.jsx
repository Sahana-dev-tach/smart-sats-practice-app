import { Outlet } from "react-router-dom";
import OfflineBanner from "./OfflineBanner";

/*
  The frame for the exam: no navigation, no decorations, nothing to
  distract. The exam screen adds its own small header (timer, exit).
*/
export default function ExamLayout() {
  return (
    <div className="exam-layout">
      <OfflineBanner />
      <main className="exam-main">
        <Outlet />
      </main>
    </div>
  );
}
