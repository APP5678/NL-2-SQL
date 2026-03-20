import React from 'react';
import ReactDOM from 'react-dom/client';
import './components/index.css'; // Path must match your components folder
import App from './components/App'; // Make sure this matches where you saved the file!

const root = ReactDOM.createRoot(document.getElementById('root'));
root.render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);