import { Switch, Route, Router as WouterRouter, useLocation } from "wouter";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { lazy, Suspense } from "react";
import { motion, MotionConfig } from "framer-motion";
import { Toaster as Sonner } from "sonner";
import { Header } from "@/components/layout/Header";
import { Footer } from "@/components/layout/Footer";
import HomePage from "@/pages/HomePage";
import TikTokPage from "@/pages/TikTokPage";
import YouTubePage from "@/pages/YouTubePage";
import InstagramPage from "@/pages/InstagramPage";
import VimeoPage from "@/pages/VimeoPage";
import HistoryPage from "@/pages/HistoryPage";
import LoginPage from "@/pages/LoginPage";
import RegisterPage from "@/pages/RegisterPage";
import BlogIndexPage from "@/pages/BlogIndexPage";
import BlogPostPage from "@/pages/BlogPostPage";
import NotFound from "@/pages/not-found";

const RemixPage = lazy(() => import("@/pages/RemixPage"));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      refetchOnWindowFocus: false,
      // An answer from the server, even an error, is final. Only a lost connection is worth a second try.
      retry: (count, error) => count < 1 && error instanceof TypeError,
    },
  },
});

function Router() {
  return (
    <Switch>
      <Route path="/" component={HomePage} />
      <Route path="/tiktok" component={TikTokPage} />
      <Route path="/youtube" component={YouTubePage} />
      <Route path="/instagram" component={InstagramPage} />
      <Route path="/vimeo" component={VimeoPage} />
      <Route path="/history" component={HistoryPage} />
      <Route path="/remix" component={RemixPage} />
      <Route path="/auth/login" component={LoginPage} />
      <Route path="/auth/register" component={RegisterPage} />
      <Route path="/blog" component={BlogIndexPage} />
      <Route path="/blog/:slug" component={BlogPostPage} />
      <Route component={NotFound} />
    </Switch>
  );
}

function Pages() {
  const [location] = useLocation();
  const isTool = location === "/remix"; // a full working screen, so no footer
  return (
    <div className="flex min-h-dvh flex-col">
      <Header />
      <motion.main
        id="main"
        key={location}
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 0.15 }}
        className="flex min-w-0 flex-1 flex-col"
      >
        <Suspense fallback={<div role="status" aria-label="Loading" className="flex-1" />}>
          <Router />
        </Suspense>
      </motion.main>
      {!isTool && <Footer />}
    </div>
  );
}

function App() {
  return (
    <MotionConfig reducedMotion="user">
      <QueryClientProvider client={queryClient}>
        <WouterRouter base={import.meta.env.BASE_URL.replace(/\/$/, "")}>
          <Pages />
        </WouterRouter>
        <Sonner theme="light" position="top-center" offset={68} mobileOffset={{ top: 68 }} closeButton toastOptions={{ classNames: { toast: "panel" } }} style={{ fontFamily: "inherit" }} />
      </QueryClientProvider>
    </MotionConfig>
  );
}

export default App;
