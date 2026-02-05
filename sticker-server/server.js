const express = require("express");
const multer = require("multer");
const cors = require("cors");
const axios = require("axios");
const FormData = require("form-data");
const fs = require("fs");
const path = require("path");

const app = express();
app.use(cors());

const upload = multer({ dest: "uploads/" });

app.post("/upload", upload.single("image"), async (req, res) => {
  console.log("Image received:", req.file);

  if (!req.file) {
    return res.status(400).json({ error: "No file uploaded" });
  }

  try {
    // Send image to Python AI server for background removal
    const formData = new FormData();
    formData.append("file", fs.createReadStream(req.file.path));

    const aiResponse = await axios.post("http://localhost:7000/remove-bg", formData, {
      headers: formData.getHeaders(),
      responseType: "arraybuffer"
    });

    // Save the processed sticker
    const stickerPath = `uploads/sticker_${Date.now()}.png`;
    fs.writeFileSync(stickerPath, aiResponse.data);

    // Clean up original upload
    fs.unlinkSync(req.file.path);

    // Return sticker URL
    const stickerUrl = `http://localhost:5000/${stickerPath}`;
    console.log("Sticker created:", stickerUrl);
    
    res.json({ stickerUrl });
  } catch (error) {
    console.error("Error processing image:", error.message);
    res.status(500).json({ error: "Failed to process image" });
  }
});

// Serve static files from uploads directory
app.use("/uploads", express.static("uploads"));

app.listen(5000, () => {
  console.log("Server running on http://localhost:5000");
});
