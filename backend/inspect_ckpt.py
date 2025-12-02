import torch

ckpt_path = r"D:\Person Search\DATN_NguyenCongTrinhDo_20203676_Code\DATN\backend\app\models\epoch=56-val_score=49.15.ckpt"
ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=False)

# In ra các keys chính
print("Keys in checkpoint:")
print(ckpt.keys())
print("Hyperparameters:")
for k, v in ckpt['hyper_parameters'].items():
    print(f"{k}: {v}")