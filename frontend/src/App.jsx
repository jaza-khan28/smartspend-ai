import React from 'react';
import { BrowserRouter, Link, Navigate, Route, Routes } from 'react-router-dom';
import { Compass, Loader2, Wallet } from 'lucide-react';
import { useApp } from './store/AppContext';
import { useAuth } from './store/AuthContext';
import Auth from './pages/Auth';
import Onboarding from './pages/Onboarding';
import Layout from './components/layout/Layout';
import { EmptyState, ToastStack } from './components/ui/Primitives';
import { STATUS_ICONS } from './lib/icons';
import Dashboard from './pages/Dashboard';
import AddExpense from './pages/AddExpense';
import AllExpenses from './pages/AllExpenses';
import Analytics from './pages/Analytics';
import Assistant from './pages/Assistant';
import Budget from './pages/Budget';
import Settings from './pages/Settings';

function NotFound() {
  return (
    <div className="card p-6">
      <EmptyState
        icon={Compass}
        title="Page not found"
        message="That route does not exist in SmartSpend AI."
        action={<Link to="/" className="btn-primary !py-2 !text-xs">Back to dashboard</Link>}
      />
    </div>
  );
}

function BootSplash() {
  return (
    <div className="grid min-h-screen place-items-center bg-canvas">
      <div className="flex flex-col items-center gap-4">
        <div className="relative">
          <div className="absolute inset-0 rounded-2xl bg-accent/40 blur-lg" />
          <div className="relative grid h-12 w-12 place-items-center rounded-2xl bg-gradient-to-br from-[#FFA14F] to-[#F2740F] shadow-glow">
            <Wallet size={21} className="text-[#1A0F04]" strokeWidth={2.4} />
          </div>
        </div>
        <div className="flex items-center gap-2 text-[11.5px] text-muted">
          <Loader2 size={13} className="animate-spin" /> Restoring your session…
        </div>
      </div>
    </div>
  );
}

export default function App() {
  const { toasts, dismissToast } = useApp();
  const { booting, isAuthed, profile } = useAuth();

  // 1. still checking the stored session → 2. no session → auth screen
  // 3. signed in but has not set numbers yet → onboarding → 4. the app
  if (booting) return (<><BootSplash /><ToastStack toasts={toasts} onDismiss={dismissToast} STATUS_ICONS={STATUS_ICONS} /></>);
  if (!isAuthed) return (<><Auth /><ToastStack toasts={toasts} onDismiss={dismissToast} STATUS_ICONS={STATUS_ICONS} /></>);
  if (profile && !profile.onboarded) return (<><Onboarding /><ToastStack toasts={toasts} onDismiss={dismissToast} STATUS_ICONS={STATUS_ICONS} /></>);

  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Dashboard />} />
          <Route path="dashboard" element={<Dashboard />} />
          <Route path="add" element={<AddExpense />} />
          <Route path="expenses" element={<AllExpenses />} />
          <Route path="analytics" element={<Analytics />} />
          <Route path="assistant" element={<Assistant />} />
          <Route path="budget" element={<Budget />} />
          <Route path="settings" element={<Settings />} />
          <Route path="404" element={<NotFound />} />
          <Route path="*" element={<Navigate to="/404" replace />} />
        </Route>
      </Routes>
      <ToastStack toasts={toasts} onDismiss={dismissToast} STATUS_ICONS={STATUS_ICONS} />
    </BrowserRouter>
  );
}
