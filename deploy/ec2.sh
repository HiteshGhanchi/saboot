#!/usr/bin/env bash
# Puts Saboot on one small AWS server (EC2) with an https link. Runs in AWS CloudShell, or in Git Bash, Linux or macOS after "aws login":
#   git clone https://github.com/HiteshGhanchi/saboot && cd saboot && bash deploy/ec2.sh
# Takes each key from your environment, or asks for it once, and keeps it encrypted in Parameter Store. Run it again to update to the newest code.
#   bash deploy/ec2.sh delete     removes everything this script made, so it stops costing money
set -euo pipefail
export AWS_DEFAULT_REGION=${REGION:-ap-south-1} AWS_PAGER=""
KEYS="DEEPGRAM_API_KEY ASSEMBLYAI_API_KEY GROQ_API_KEY NVIDIA_API_KEY FI_API_KEY FI_SECRET_KEY"
N=saboot
TAG="Key=app,Value=$N"
export MSYS_NO_PATHCONV=1  # Git Bash on Windows would rewrite names that start with /
aws() { command aws "$@" | tr -d '\r'; }
TMPF=.saboot-deploy.tmp
trap 'rm -f $TMPF $TMPF.err' EXIT

server() { aws ec2 describe-instances --filters "Name=tag:app,Values=$N" "Name=instance-state-name,Values=pending,running,stopping,stopped" --query 'Reservations[].Instances[].InstanceId' --output text; }
address() { aws ec2 describe-addresses --filters "Name=tag:app,Values=$N" --query "Addresses[0].$1" --output text; }
group() { aws ec2 describe-security-groups --filters "Name=group-name,Values=$N" "Name=tag:app,Values=$N" --query 'SecurityGroups[0].GroupId' --output text; }

if [ "${1:-}" = delete ]; then
  read -rp "Delete the Saboot server, its address and its saved keys in $AWS_DEFAULT_REGION? Type yes: " OK
  [ "$OK" = yes ] || exit 1
  ID=$(server); [ -n "$ID" ] && aws ec2 terminate-instances --instance-ids $ID >/dev/null && aws ec2 wait instance-terminated --instance-ids $ID
  A=$(address AllocationId); [ "$A" != None ] && aws ec2 release-address --allocation-id "$A"
  G=$(group); [ "$G" != None ] && aws ec2 delete-security-group --group-id "$G" >/dev/null
  for K in $KEYS; do aws ssm delete-parameter --name "/$N/$K" 2>/dev/null || true; done
  aws iam remove-role-from-instance-profile --instance-profile-name $N --role-name $N 2>/dev/null || true
  aws iam delete-instance-profile --instance-profile-name $N 2>/dev/null || true
  aws iam delete-role-policy --role-name $N --policy-name keys 2>/dev/null || true
  aws iam detach-role-policy --role-name $N --policy-arn arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore 2>/dev/null || true
  aws iam delete-role --role-name $N 2>/dev/null || true
  echo "Deleted."; exit
fi

ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
echo "Account $ACCOUNT, region $AWS_DEFAULT_REGION"

for K in $KEYS; do
  aws ssm get-parameter --name "/$N/$K" >/dev/null 2>&1 && continue
  V=${!K:-}
  if [ -n "$V" ]; then echo "$K: taken from your environment"; else read -rsp "$K (nothing shows while you paste; Enter alone skips it): " V; echo; fi
  V=$(printf %s "$V" | tr -d '[:space:]')
  [ -z "$V" ] && continue
  (umask 077; printf %s "$V" > $TMPF)
  aws ssm put-parameter --name "/$N/$K" --type SecureString --value file://$TMPF >/dev/null
  rm -f $TMPF
  unset V
done

ID=$(server)
if [ -n "$ID" ]; then
  aws ssm send-command --instance-ids $ID --document-name AWS-RunShellScript --parameters 'commands=["/opt/saboot-run.sh"],executionTimeout=["1800"]' >/dev/null
  echo "Updating the server. The link stays the same: https://$N.$(address PublicIp | tr . -).sslip.io"; exit
fi

# The server may read its own keys and nothing else of yours. AWS's own policy lets you open a terminal on it without SSH.
if ! aws iam get-role --role-name $N >/dev/null 2>&1; then
  aws iam create-role --role-name $N --tags $TAG --assume-role-policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"ec2.amazonaws.com"},"Action":"sts:AssumeRole"}]}' >/dev/null
fi
aws iam put-role-policy --role-name $N --policy-name keys --policy-document "{\"Version\":\"2012-10-17\",\"Statement\":[{\"Effect\":\"Allow\",\"Action\":\"ssm:GetParametersByPath\",\"Resource\":[\"arn:aws:ssm:$AWS_DEFAULT_REGION:$ACCOUNT:parameter/$N\",\"arn:aws:ssm:$AWS_DEFAULT_REGION:$ACCOUNT:parameter/$N/*\"]}]}"
aws iam attach-role-policy --role-name $N --policy-arn arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore
if ! aws iam get-instance-profile --instance-profile-name $N >/dev/null 2>&1; then
  aws iam create-instance-profile --instance-profile-name $N >/dev/null
  aws iam add-role-to-instance-profile --instance-profile-name $N --role-name $N
fi

G=$(group)
if [ "$G" = None ]; then
  G=$(aws ec2 create-security-group --group-name $N --description "Saboot: web only" --tag-specifications "ResourceType=security-group,Tags=[{$TAG}]" --query GroupId --output text)
  for P in 80 443; do aws ec2 authorize-security-group-ingress --group-id "$G" --protocol tcp --port $P --cidr 0.0.0.0/0 >/dev/null; done
fi

[ "$(address AllocationId)" != None ] || aws ec2 allocate-address --tag-specifications "ResourceType=elastic-ip,Tags=[{$TAG}]" >/dev/null
HOST="$N.$(address PublicIp | tr . -).sslip.io"  # a free name that points at the address in it, so https works without buying a domain

sed "s/@HOST@/$HOST/; s/@REGION@/$AWS_DEFAULT_REGION/" deploy/ec2-boot.sh > $TMPF

echo "Starting the server"
for TRY in 1 2 3 4 5 6; do  # a new role takes a few seconds before a server can use it
  ID=$(aws ec2 run-instances --instance-type t3.small --image-id resolve:ssm:/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64 \
    --security-group-ids "$G" --iam-instance-profile Name=$N --user-data file://$TMPF \
    --metadata-options HttpTokens=required,HttpPutResponseHopLimit=1 \
    --block-device-mappings 'DeviceName=/dev/xvda,Ebs={VolumeSize=20,VolumeType=gp3,Encrypted=true}' \
    --tag-specifications "ResourceType=instance,Tags=[{$TAG},{Key=Name,Value=$N}]" --query 'Instances[0].InstanceId' --output text 2>$TMPF.err) && break
  grep -qi "instance profile" $TMPF.err && [ $TRY -lt 6 ] || { cat $TMPF.err; exit 1; }
  sleep 8
done
aws ec2 wait instance-running --instance-ids "$ID"
aws ec2 associate-address --instance-id "$ID" --allocation-id "$(address AllocationId)" >/dev/null

echo "Building Saboot on the server. This can take 10 minutes."
for _ in $(seq 90); do
  if curl -fsS -m 5 "https://$HOST/health" >/dev/null 2>&1; then echo; echo "Live link: https://$HOST"; exit; fi
  printf .; sleep 10
done
echo; echo "Not ready yet. Server log:"; aws ec2 get-console-output --instance-id "$ID" --latest --query Output --output text | tail -40
echo "It may still come up at https://$HOST"
