/*
 * Публичная конфигурация Firebase (ключи веб-приложения не секретны).
 * Если этот файл заполнен, сайт работает через Firestore + Cloudinary.
 * Если очистить значения — сайт вернётся к локальному FastAPI (/api).
 */
window.HONORTECH_FIREBASE = {
  apiKey: "AIzaSyDIEmHMouQx5L3ucBtjVE4MCDlmZRdsIJQ",
  authDomain: "burmalgram-chat-2026.firebaseapp.com",
  projectId: "burmalgram-chat-2026",
  storageBucket: "burmalgram-chat-2026.firebasestorage.app",
  messagingSenderId: "337288128403",
  appId: "1:337288128403:web:50c6b02f93640f84e32a66",
};

window.HONORTECH_CLOUDINARY = {
  cloudName: "vocbhqrv",
  uploadPreset: "burmalgram_unsigned",
};
