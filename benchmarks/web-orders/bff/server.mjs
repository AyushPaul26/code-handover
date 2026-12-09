import express from "express";
import axios from "axios";

const app = express();
axios.defaults.baseURL = process.env.ORDERS_API_ORIGIN;
app.post("/web/orders/:id/cancel", async (req, res, next) => {
  try {
    const id = encodeURIComponent(req.params.id);
    const reply = await axios.post(`/api/orders/${id}/cancel`);
    res.sendStatus(reply.status);
  } catch (error) {
    if (error.response) return res.sendStatus(error.response.status);
    next(error);
  }
});
export default app;
