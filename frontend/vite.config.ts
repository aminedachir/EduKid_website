import react from '@vitejs/plugin-react';
// In development, /api is forwarded to Flask, so the browser sees a single origin.
export default {plugins:[react()],server:{proxy:{'/api':'http://127.0.0.1:5000'}}};
