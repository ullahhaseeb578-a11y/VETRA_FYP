import { useCallback, useEffect, useState } from 'react';
import Layout from './components/Layout';
import UploadPage from './pages/UploadPage';
import { checkBackendHealth } from './services/api';

function App() {
  const [backendStatus, setBackendStatus] = useState('checking');

  const pingHealth = useCallback(async () => {
    setBackendStatus('checking');
    try {
      await checkBackendHealth();
      setBackendStatus('online');
    } catch {
      setBackendStatus('offline');
    }
  }, []);

  useEffect(() => {
    pingHealth();
  }, [pingHealth]);

  return (
    <Layout backendStatus={backendStatus} onRetryHealth={pingHealth}>
      <UploadPage />
    </Layout>
  );
}

export default App;
