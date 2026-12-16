const { ethers } = require("hardhat");

async function main() {
  const [deployer] = await ethers.getSigners();
  console.log("Deploying AuditLedger with account:", deployer.address);

  const AuditLedger = await ethers.getContractFactory("AuditLedger");
  const contract = await AuditLedger.deploy();
  await contract.waitForDeployment();

  const address = await contract.getAddress();
  console.log("AuditLedger deployed to:", address);

  // Write address to file for other services to read
  const fs = require("fs");
  fs.writeFileSync(
    "deployed-address.json",
    JSON.stringify({ address, network: hre.network.name }, null, 2)
  );
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
