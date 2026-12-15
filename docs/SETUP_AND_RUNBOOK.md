# Chạy tool trên MuMuPlayer

Mở game trên MuMu, thay GAME_ID và SERIAL bằng plugin và thiết bị cần chạy. Mỗi instance (`127.0.0.1:16384`, `127.0.0.1:16416`, ...) được khóa độc lập theo serial để tránh xung đột khi chạy song song nhiều game.

```powershell
python -m src.main --mode list-games
python -m src.main --mode list-instances
python -m src.main --game GAME_ID --adb-serial SERIAL --mode probe
python -m src.main --game GAME_ID --adb-serial SERIAL --mode live --dry-run
python -m src.main --game GAME_ID --adb-serial SERIAL --mode live
```

Dừng bằng `Ctrl+C` hoặc nút `Dừng phiên` trong app.
