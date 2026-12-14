import { useRoute } from "./router";
import { StaffShell } from "./pages/StaffShell";
import { GuestPage } from "./pages/GuestPage";
import { NotFoundPage } from "./pages/NotFoundPage";

export function App() {
  const route = useRoute();
  if (route.name === "guest") {
    return <GuestPage initialRoom={route.room} />;
  }
  if (route.name === "notfound") {
    return <NotFoundPage />;
  }
  return <StaffShell route={route} />;
}
