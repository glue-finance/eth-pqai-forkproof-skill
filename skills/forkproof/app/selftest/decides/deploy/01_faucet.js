// The deploy step of the fixture: it names one contract kept in a folder whose name says a testing harness.
module.exports = async ({ deployments, getNamedAccounts }) => {
  const { deployer } = await getNamedAccounts();
  await deployments.deploy("ShippedFaucet", { from: deployer });
};
