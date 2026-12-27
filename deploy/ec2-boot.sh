#!/bin/bash
# Runs once when the EC2 server first starts. deploy/ec2.sh fills in the two values between @ signs.
set -eux
dd if=/dev/zero of=/swapfile bs=1M count=2048 && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile  # room for the build
echo '/swapfile none swap sw 0 0' >> /etc/fstab
dnf install -y docker git
systemctl enable --now docker
git clone https://github.com/HiteshGhanchi/saboot /opt/saboot

cat > /opt/saboot-run.sh <<'RUN'
#!/bin/bash
# Newest code, keys from Parameter Store, then start. Used for the first start and for updates.
set -eu
cd /opt/saboot && git pull -q
docker build -t saboot .
install -m 600 /dev/null /root/saboot.env
aws ssm get-parameters-by-path --region @REGION@ --path /saboot --with-decryption --query 'Parameters[].[Name,Value]' --output text | sed 's|^/saboot/||; s|\t|=|' > /root/saboot.env
docker rm -f saboot 2>/dev/null || true
docker run -d --name saboot --restart always --network web --memory 1500m --log-opt max-size=10m --env-file /root/saboot.env saboot
docker image prune -f
RUN
chmod 700 /opt/saboot-run.sh
docker network create web
docker run -d --name caddy --restart always --network web -p 80:80 -p 443:443 -v caddy:/data --log-opt max-size=10m caddy:2 caddy reverse-proxy --from @HOST@ --to saboot:8080
/opt/saboot-run.sh
