import { Navigate, Outlet } from "react-router-dom";
import useStudent from "../../hooks/useStudent";

/* Screens inside this need a chosen profile; without one, go to the welcome screen. */
export default function RequireStudent() {
  const { student } = useStudent();

  if (!student) {
    return <Navigate to="/" replace />;
  }
  return <Outlet />;
}
