"""Static CNN from StegoGuard commit d66c6cf0, limited to image inference."""
import torch
import torch.nn as nn
import torch.nn.functional as F

class HighPassLayer(nn.Module):
    def __init__(self):
        super().__init__()
        kernel1 = torch.tensor([[0,0,0],[0,1,-1],[0,0,0]], dtype=torch.float32)
        kernel2 = torch.tensor([[0,0,0],[0,1,0],[0,-1,0]], dtype=torch.float32)
        kernel3 = torch.tensor([[0,-1,0],[-1,4,-1],[0,-1,0]], dtype=torch.float32)
        base_kernels = torch.stack([kernel1, kernel2, kernel3])
        base_kernels = base_kernels.unsqueeze(1)
        weight = base_kernels.repeat(3,1,1,1)
        self.weight = nn.Parameter(weight, requires_grad=False)
    def forward(self, x):
        return F.conv2d(x, self.weight, padding=1, groups=3)


class ResidualBlock(nn.Module):
    def __init__(self, channels):
        super().__init__()
        self.conv1 = nn.Conv2d(channels, channels, 3, padding=1)
        self.bn1 = nn.BatchNorm2d(channels)
        self.conv2 = nn.Conv2d(channels, channels, 3, padding=1)
        self.bn2 = nn.BatchNorm2d(channels)
    def forward(self, x):
        identity = x
        out = F.relu(self.bn1(self.conv1(x)))
        out = self.bn2(self.conv2(out))
        out += identity
        return F.relu(out)


class StegoHighClassNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.hpf = HighPassLayer()
        self.conv1 = nn.Conv2d(9, 64, 3, padding=1)
        self.bn1 = nn.BatchNorm2d(64)
        self.res1 = ResidualBlock(64)
        self.res2 = ResidualBlock(64)
        self.res3 = ResidualBlock(64)
        self.conv2 = nn.Conv2d(64, 128, 3, padding=1)
        self.bn2 = nn.BatchNorm2d(128)
        self.pool = nn.AdaptiveAvgPool2d((1,1))
        self.fc = nn.Linear(128, 1)
    def forward(self, x):
        x = self.hpf(x)
        x = F.relu(self.bn1(self.conv1(x)))
        x = self.res1(x)
        x = self.res2(x)
        x = self.res3(x)
        x = F.relu(self.bn2(self.conv2(x)))
        x = self.pool(x)
        x = x.view(x.size(0), -1)
        x = self.fc(x)
        return x
