// The second deploy step of the fixture: it creates one contract directly, and only talks to another that the app created.
module.exports = async ({ deployments, ethers, getNamedAccounts }) => {
  const { deployer } = await getNamedAccounts();
  await deployments.deploy("BackByHand", { from: deployer });
  const back = await ethers.getContractAt("Back", process.env.BACK);
  console.log(await back.front());
};
