import { useRoute } from "./router";
import { StaffShell } from "./pages/StaffShell";
import { GuestPage } from "./pages/GuestPage";

export function App() {
  const route = useRoute();
  if (route.name === "guest") {
    return <GuestPage initialRoom={route.room} />;
  }
  return <StaffShell route={route} />;
}
